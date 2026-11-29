import json
from collections.abc import MutableMapping, Sequence
from math import isfinite
from time import perf_counter
from typing import TYPE_CHECKING
from uuid import UUID

from pydantic import ValidationError

from app.answering.config import AnswerGenerationConfig
from app.answering.context import ContextBuilder
from app.answering.errors import (
    AnswerGenerationError,
    AnswerValidationError,
    ContextBudgetError,
    InvalidCitationError,
    LLMConfigurationError,
)
from app.answering.models import (
    AnswerDraft,
    ConversationMessage,
    GroundedAnswer,
    GroundedAnswerSection,
    SourceReference,
)
from app.answering.prompts import COURSE_TUTOR_SYSTEM_PROMPT
from app.answering.provider import (
    GenerationRequest,
    GenerationResult,
    LLMMessage,
    LLMProvider,
)
from app.answering.tokenizer import TiktokenTokenCounter, TokenCounter
from app.retrieval.schemas import RetrievedChunk

if TYPE_CHECKING:
    from app.core.config import Settings

ABSTENTION_TEXT = (
    "I couldn't find enough relevant information in this course to answer that "
    "confidently."
)
SYSTEM_MESSAGE_OVERHEAD_TOKENS = 8


class RAGAnswerService:
    """Generates answers grounded in retrieved course chunks."""

    def __init__(
        self,
        provider: LLMProvider,
        token_counter: TokenCounter,
        config: AnswerGenerationConfig | None = None,
        context_builder: ContextBuilder | None = None,
    ) -> None:
        self.provider = provider
        self.token_counter = token_counter
        self.config = config or AnswerGenerationConfig()
        self.context_builder = context_builder or ContextBuilder(
            token_counter=token_counter,
            max_sources=self.config.max_sources,
        )

    async def aclose(self) -> None:
        """Release the configured provider's asynchronous client."""

        await self.provider.aclose()

    async def generate(
        self,
        query: str,
        retrieved_chunks: Sequence[RetrievedChunk],
        conversation_history: Sequence[ConversationMessage] = (),
        telemetry: MutableMapping[str, object] | None = None,
    ) -> GroundedAnswer:
        """Return a structured answer with database-derived source references."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("A non-empty student query is required.")

        retrieved_course_ids = {chunk.course_id for chunk in retrieved_chunks}
        if len(retrieved_course_ids) > 1:
            raise AnswerGenerationError(
                "Retrieved chunks for one answer must belong to a single course."
            )

        acceptable_chunks = [
            chunk
            for chunk in retrieved_chunks
            if (chunk.similarity is None and self.config.min_source_similarity is None)
            or (
                chunk.similarity is not None
                and isfinite(chunk.similarity)
                and (
                    self.config.min_source_similarity is None
                    or chunk.similarity >= self.config.min_source_similarity
                )
            )
        ]
        if not acceptable_chunks:
            if telemetry is not None:
                telemetry["abstained"] = True
            return self._abstention()

        validated_history = [
            ConversationMessage.model_validate(message)
            for message in conversation_history
        ]
        available_context_tokens = (
            self.config.input_token_budget
            - self.token_counter.count_tokens(COURSE_TUTOR_SYSTEM_PROMPT)
            - self.token_counter.count_tokens(
                json.dumps(
                    AnswerDraft.model_json_schema(),
                    separators=(",", ":"),
                )
            )
            - SYSTEM_MESSAGE_OVERHEAD_TOKENS
        )
        if available_context_tokens < 1:
            raise ContextBudgetError(
                "The configured input budget cannot fit the prompt and response schema."
            )
        context = self.context_builder.build(
            query=query,
            chunks=acceptable_chunks,
            token_budget=available_context_tokens,
            conversation_history=validated_history,
            history_token_budget=self.config.history_token_budget,
        )
        if not context.sources:
            if telemetry is not None:
                telemetry["abstained"] = True
            return self._abstention()

        if telemetry is not None:
            telemetry["context"] = context.user_message
            telemetry["input_tokens"] = (
                context.token_count
                + self.token_counter.count_tokens(COURSE_TUTOR_SYSTEM_PROMPT)
                + self.token_counter.count_tokens(
                    json.dumps(
                        AnswerDraft.model_json_schema(),
                        separators=(",", ":"),
                    )
                )
                + SYSTEM_MESSAGE_OVERHEAD_TOKENS
            )
            telemetry["token_counts_estimated"] = True

        request = GenerationRequest(
            system_prompt=COURSE_TUTOR_SYSTEM_PROMPT,
            messages=[
                *[
                    LLMMessage(role=message.role, content=message.content)
                    for message in context.conversation_history
                ],
                LLMMessage(role="user", content=context.user_message),
            ],
            max_output_tokens=self.config.output_token_budget,
        )

        generation_started = perf_counter()
        try:
            generated = await self.provider.generate(request, AnswerDraft)
            generation_latency_ms = (perf_counter() - generation_started) * 1_000
            provider_usage = None
            if isinstance(generated, GenerationResult):
                provider_usage = generated.usage
                generated = generated.output
            draft = (
                generated
                if isinstance(generated, AnswerDraft)
                else AnswerDraft.model_validate(generated)
            )
        except ValidationError as exc:
            raise AnswerGenerationError(
                "The provider returned an invalid structured answer."
            ) from exc

        if telemetry is not None:
            telemetry["generation_latency_ms"] = generation_latency_ms
            telemetry["output_tokens"] = (
                provider_usage.output_tokens
                if provider_usage is not None
                else self.token_counter.count_tokens(
                    json.dumps(draft.model_dump(), separators=(",", ":"))
                )
            )
            if provider_usage is not None:
                telemetry["input_tokens"] = provider_usage.input_tokens
                telemetry["token_counts_estimated"] = False

        answer = self._validate_and_resolve(draft, context.sources)
        if telemetry is not None:
            telemetry["abstained"] = answer.abstained
        return answer

    def _validate_and_resolve(
        self,
        draft: AnswerDraft,
        context_sources: Sequence[RetrievedChunk],
    ) -> GroundedAnswer:
        source_map = {chunk.chunk_id: chunk for chunk in context_sources}

        if draft.abstained:
            if draft.source_chunk_ids or draft.sections:
                raise AnswerValidationError(
                    "Abstained answers cannot include source citations or sections."
                )
            return self._abstention()

        if not draft.answer.strip():
            raise AnswerValidationError("Generated answer text cannot be empty.")

        answer_sources = self._resolve_citations(
            draft.source_chunk_ids,
            source_map,
        )
        if not answer_sources:
            raise InvalidCitationError(
                "A non-abstained answer must cite retrieved source chunks."
            )

        sections: list[GroundedAnswerSection] = []
        section_source_ids: set[UUID] = set()
        for section in draft.sections:
            if not section.heading.strip() or not section.content.strip():
                raise AnswerValidationError(
                    "Generated answer sections require a heading and content."
                )
            section_sources = self._resolve_citations(
                section.source_chunk_ids,
                source_map,
            )
            if not section_sources:
                raise InvalidCitationError(
                    "Every generated answer section must cite supporting sources."
                )
            section_source_ids.update(source.chunk_id for source in section_sources)
            sections.append(
                GroundedAnswerSection(
                    heading=section.heading.strip(),
                    content=section.content.strip(),
                    sources=section_sources,
                )
            )

        answer_source_ids = {source.chunk_id for source in answer_sources}
        if sections and section_source_ids != answer_source_ids:
            raise AnswerValidationError(
                "Top-level citations must match the sources used by answer sections."
            )

        return GroundedAnswer(
            answer=draft.answer.strip(),
            sources=answer_sources,
            sections=sections,
            abstained=False,
        )

    @staticmethod
    def _resolve_citations(
        source_ids: Sequence[str],
        source_map: dict[UUID, RetrievedChunk],
    ) -> list[SourceReference]:
        references: list[SourceReference] = []
        seen_ids: set[UUID] = set()

        for raw_id in source_ids:
            try:
                source_id = UUID(raw_id)
            except (TypeError, ValueError, AttributeError) as exc:
                raise InvalidCitationError(
                    "Generated source ID is not a valid UUID."
                ) from exc

            if source_id in seen_ids:
                raise InvalidCitationError("Generated source IDs must be unique.")
            if source_id not in source_map:
                raise InvalidCitationError(
                    "Generated source ID was not present in the retrieved context."
                )

            seen_ids.add(source_id)
            chunk = source_map[source_id]
            references.append(
                SourceReference(
                    chunk_id=chunk.chunk_id,
                    course_id=chunk.course_id,
                    course_title=chunk.course_title,
                    section_id=chunk.section_id,
                    section_title=chunk.section_title,
                    lesson_id=chunk.lesson_id,
                    lesson_title=chunk.lesson_title,
                    start_ms=chunk.start_ms,
                    end_ms=chunk.end_ms,
                    source_cue_sequences=chunk.source_cue_sequences,
                    chunk_metadata=chunk.chunk_metadata,
                    excerpt=chunk.content,
                )
            )

        return references

    @staticmethod
    def _abstention() -> GroundedAnswer:
        return GroundedAnswer(
            answer=ABSTENTION_TEXT,
            sources=[],
            sections=[],
            abstained=True,
        )


def create_rag_answer_service(
    settings: Settings,
    provider: LLMProvider | None = None,
) -> RAGAnswerService:
    """Build the configured provider and token-budgeted RAG service."""

    if provider is None:
        if settings.llm_provider.casefold() != "openai":
            raise LLMConfigurationError(
                f"Unsupported LLM provider: {settings.llm_provider}."
            )

        from app.answering.providers.openai import create_openai_provider

        provider = create_openai_provider(settings)

    config = AnswerGenerationConfig(
        input_token_budget=settings.llm_input_token_budget,
        history_token_budget=settings.llm_history_token_budget,
        output_token_budget=settings.llm_output_token_budget,
        max_sources=settings.llm_max_sources,
        min_source_similarity=settings.llm_min_source_similarity,
    )
    token_counter = TiktokenTokenCounter(settings.llm_tokenizer_encoding)
    return RAGAnswerService(
        provider=provider,
        token_counter=token_counter,
        config=config,
    )
