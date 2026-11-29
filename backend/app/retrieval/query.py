import json
import re
import unicodedata
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.answering.models import ConversationMessage
from app.answering.provider import (
    GenerationRequest,
    GenerationResult,
    LLMMessage,
    LLMProvider,
)

QUERY_TRANSFORMATION_PROMPT = """\
You rewrite student questions only to improve course-transcript search.
Use conversation history only to resolve references in the current question.
Do not answer the question or introduce facts, entities, or technical terms
that are not present in the question or conversation. Preserve identifiers.
Return one standalone search query, or up to three independent queries when
the question clearly contains multiple information needs.
"""

FOLLOW_UP_PATTERN = re.compile(
    r"\b(it|this|that|these|those|they|them|above|previously|"
    r"what about|how about|and then|what next)\b",
    re.IGNORECASE,
)
MULTI_PART_PATTERN = re.compile(
    r"\b(compare|difference between|versus|vs\.?|and also|as well as)\b|"
    r"\band\s+(what|how|why|when|where|which|who|does|do|is|are)\b",
    re.IGNORECASE,
)


class QueryTransformationError(RuntimeError):
    """Raised when a requested query rewrite is invalid or unavailable."""


class QueryTransformDraft(BaseModel):
    """Untrusted provider output containing query text only."""

    model_config = ConfigDict(extra="forbid")

    search_queries: list[str] = Field(min_length=1, max_length=3)

    @field_validator("search_queries")
    @classmethod
    def validate_search_queries(cls, values: list[str]) -> list[str]:
        cleaned = [" ".join(value.split()) for value in values]
        if any(not value for value in cleaned):
            raise ValueError("Search queries cannot be empty.")
        if len({value.casefold() for value in cleaned}) != len(cleaned):
            raise ValueError("Search queries must be unique.")
        return cleaned


class TransformedQuery(BaseModel):
    """Normalized query plan consumed by retrieval."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    original_query: str
    normalized_query: str
    search_queries: list[str]
    transformed: bool
    provider_input_tokens: int | None = Field(default=None, ge=0)
    provider_output_tokens: int | None = Field(default=None, ge=0)
    reason: Literal[
        "normalization_only",
        "conversation_follow_up",
        "multi_part",
        "retrieval_correction",
    ]


def normalize_query(query: str) -> str:
    """Apply deterministic Unicode and whitespace normalization only."""

    if not isinstance(query, str) or not query.strip():
        raise ValueError("A non-empty query is required.")
    return " ".join(unicodedata.normalize("NFKC", query).split())


class QueryTransformer:
    """Uses the configured LLM only for detected follow-ups or multi-part asks."""

    def __init__(
        self,
        provider: LLMProvider | None = None,
        *,
        enabled: bool = True,
        decompose_multi_part: bool = True,
        max_history_messages: int = 6,
        max_history_characters: int = 6_000,
        max_output_tokens: int = 256,
    ) -> None:
        if max_history_messages < 0:
            raise ValueError("max_history_messages cannot be negative.")
        if max_history_characters < 1:
            raise ValueError("max_history_characters must be positive.")
        if max_output_tokens < 1:
            raise ValueError("max_output_tokens must be positive.")
        self.provider = provider
        self.enabled = enabled
        self.decompose_multi_part = decompose_multi_part
        self.max_history_messages = max_history_messages
        self.max_history_characters = max_history_characters
        self.max_output_tokens = max_output_tokens

    async def transform(
        self,
        query: str,
        conversation_history: Sequence[ConversationMessage] = (),
    ) -> TransformedQuery:
        normalized = normalize_query(query)
        history = self._bounded_history(conversation_history)
        has_follow_up = bool(history and FOLLOW_UP_PATTERN.search(normalized))
        has_multiple_parts = self.decompose_multi_part and (
            normalized.count("?") > 1 or bool(MULTI_PART_PATTERN.search(normalized))
        )

        if not self.enabled or self.provider is None:
            return self._unchanged(query, normalized)
        if not has_follow_up and not has_multiple_parts:
            return self._unchanged(query, normalized)

        reason = "conversation_follow_up" if has_follow_up else "multi_part"
        return await self._generate(
            query,
            normalized,
            history,
            reason=reason,
            allow_decomposition=has_multiple_parts,
        )

    async def rewrite_for_retrieval(
        self,
        query: str,
        conversation_history: Sequence[ConversationMessage] = (),
    ) -> TransformedQuery:
        """Rewrite once after retrieval provides evidence that correction is needed."""

        normalized = normalize_query(query)
        if not self.enabled or self.provider is None:
            return self._unchanged(query, normalized)
        history = self._bounded_history(conversation_history)
        return await self._generate(
            query,
            normalized,
            history,
            reason="retrieval_correction",
            allow_decomposition=False,
        )

    def _bounded_history(
        self,
        messages: Sequence[ConversationMessage],
    ) -> list[ConversationMessage]:
        if self.max_history_messages == 0:
            return []
        selected: list[ConversationMessage] = []
        total_characters = 0
        for raw_message in reversed(messages):
            message = ConversationMessage.model_validate(raw_message)
            if len(selected) >= self.max_history_messages:
                break
            message_characters = len(message.content)
            if total_characters + message_characters > self.max_history_characters:
                break
            selected.append(message)
            total_characters += message_characters
        return list(reversed(selected))

    async def _generate(
        self,
        original: str,
        normalized: str,
        history: Sequence[ConversationMessage],
        *,
        reason: Literal[
            "conversation_follow_up",
            "multi_part",
            "retrieval_correction",
        ],
        allow_decomposition: bool,
    ) -> TransformedQuery:
        if self.provider is None:
            raise QueryTransformationError(
                "A query-transformation provider is not configured."
            )
        user_input = json.dumps(
            {
                "question": normalized,
                "history": [
                    {"role": message.role, "content": message.content}
                    for message in history
                ],
                "decomposition_allowed": allow_decomposition,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        request = GenerationRequest(
            system_prompt=QUERY_TRANSFORMATION_PROMPT,
            messages=[LLMMessage(role="user", content=user_input)],
            max_output_tokens=self.max_output_tokens,
        )
        try:
            generated = await self.provider.generate(request, QueryTransformDraft)
            usage = None
            if isinstance(generated, GenerationResult):
                usage = generated.usage
                generated = generated.output
            draft = (
                generated
                if isinstance(generated, QueryTransformDraft)
                else QueryTransformDraft.model_validate(generated)
            )
        except ValidationError as exc:
            raise QueryTransformationError(
                "The provider returned invalid query transformations."
            ) from exc

        if not allow_decomposition and len(draft.search_queries) != 1:
            raise QueryTransformationError(
                "A non-decomposition rewrite must return exactly one query."
            )
        return TransformedQuery(
            original_query=original,
            normalized_query=normalized,
            search_queries=draft.search_queries,
            transformed=True,
            provider_input_tokens=(usage.input_tokens if usage is not None else None),
            provider_output_tokens=(usage.output_tokens if usage is not None else None),
            reason=reason,
        )

    @staticmethod
    def _unchanged(original: str, normalized: str) -> TransformedQuery:
        return TransformedQuery(
            original_query=original,
            normalized_query=normalized,
            search_queries=[normalized],
            transformed=False,
            reason="normalization_only",
        )
