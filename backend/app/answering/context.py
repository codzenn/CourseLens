import json
import re
from collections.abc import Sequence
from math import isfinite
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.answering.errors import ContextBudgetError
from app.answering.models import ConversationMessage
from app.answering.tokenizer import TokenCounter
from app.retrieval.schemas import RetrievedChunk

MESSAGE_TOKEN_OVERHEAD = 4
MAX_OVERLAP_WORDS = 64
MIN_OVERLAP_WORDS = 3


class BuiltContext(BaseModel):
    """Budgeted context sent to the model and its trusted source mapping."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    user_message: str
    sources: list[RetrievedChunk]
    conversation_history: list[ConversationMessage]
    token_count: int


class ContextBuilder:
    """Selects complete, ranked sources and formats them as untrusted JSON data."""

    def __init__(self, token_counter: TokenCounter, max_sources: int = 12) -> None:
        if (
            isinstance(max_sources, bool)
            or not isinstance(max_sources, int)
            or max_sources < 1
        ):
            raise ValueError("max_sources must be a positive integer.")
        self.token_counter = token_counter
        self.max_sources = max_sources

    def build(
        self,
        query: str,
        chunks: Sequence[RetrievedChunk],
        token_budget: int,
        conversation_history: Sequence[ConversationMessage] = (),
        history_token_budget: int = 2_000,
    ) -> BuiltContext:
        """Build a bounded prompt without truncating source text or metadata."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("A non-empty student query is required.")
        if (
            isinstance(token_budget, bool)
            or not isinstance(token_budget, int)
            or token_budget < 1
        ):
            raise ValueError("token_budget must be a positive integer.")
        if (
            isinstance(history_token_budget, bool)
            or not isinstance(history_token_budget, int)
            or history_token_budget < 0
        ):
            raise ValueError("history_token_budget cannot be negative.")

        history = self._select_history(conversation_history, history_token_budget)
        sources: list[RetrievedChunk] = []
        source_texts: list[str] = []
        seen_ids: set[UUID] = set()

        base_message = self._serialize(query.strip(), sources, source_texts)
        base_tokens = self._total_tokens(base_message, history)
        while base_tokens > token_budget and history:
            history.pop(0)
            base_tokens = self._total_tokens(base_message, history)

        if base_tokens > token_budget:
            raise ContextBudgetError(
                "The query exceeds the available input token budget."
            )

        def rank_key(chunk: RetrievedChunk) -> tuple[float, str]:
            for score in (
                chunk.reranker_score,
                chunk.fusion_score,
                chunk.similarity,
                chunk.lexical_score,
            ):
                if score is not None and isfinite(score):
                    return -score, str(chunk.chunk_id)
            return float("inf"), str(chunk.chunk_id)

        ranked_chunks = sorted(chunks, key=rank_key)

        for chunk in ranked_chunks:
            if len(sources) >= self.max_sources:
                break
            if chunk.chunk_id in seen_ids or not chunk.content.strip():
                continue

            selected_text = self._remove_overlap(chunk, sources, source_texts)
            if not selected_text:
                continue

            candidate_sources = [*sources, chunk]
            candidate_texts = [*source_texts, selected_text]
            candidate_message = self._serialize(
                query.strip(),
                candidate_sources,
                candidate_texts,
            )
            candidate_tokens = self._total_tokens(candidate_message, history)

            if candidate_tokens > token_budget:
                continue

            sources.append(chunk)
            source_texts.append(selected_text)
            seen_ids.add(chunk.chunk_id)
            base_message = candidate_message
            base_tokens = candidate_tokens

        return BuiltContext(
            user_message=base_message,
            sources=sources,
            conversation_history=history,
            token_count=base_tokens,
        )

    def _select_history(
        self,
        messages: Sequence[ConversationMessage],
        token_budget: int,
    ) -> list[ConversationMessage]:
        selected: list[ConversationMessage] = []

        for message in reversed(messages):
            candidate = [message, *selected]
            if self._history_tokens(candidate) <= token_budget:
                selected = candidate
            else:
                break

        return selected

    def _history_tokens(self, messages: Sequence[ConversationMessage]) -> int:
        return sum(
            self.token_counter.count_tokens(message.content) + MESSAGE_TOKEN_OVERHEAD
            for message in messages
        )

    def _total_tokens(
        self,
        user_message: str,
        history: Sequence[ConversationMessage],
    ) -> int:
        return self.token_counter.count_tokens(user_message) + self._history_tokens(
            history
        )

    @staticmethod
    def _serialize(
        query: str,
        sources: Sequence[RetrievedChunk],
        source_texts: Sequence[str],
    ) -> str:
        source_records = []
        for chunk, content in zip(sources, source_texts, strict=True):
            source_records.append(
                {
                    "source_chunk_id": str(chunk.chunk_id),
                    "course": {
                        "id": str(chunk.course_id),
                        "title": chunk.course_title,
                    },
                    "section": {
                        "id": str(chunk.section_id),
                        "title": chunk.section_title,
                    },
                    "lesson": {
                        "id": str(chunk.lesson_id),
                        "title": chunk.lesson_title,
                    },
                    "timestamp_ms": {
                        "start": chunk.start_ms,
                        "end": chunk.end_ms,
                    },
                    "source_cue_sequences": chunk.source_cue_sequences,
                    "chunk_metadata": chunk.chunk_metadata,
                    "transcript_text": content,
                }
            )

        return json.dumps(
            {
                "student_query": query,
                "retrieved_sources": source_records,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )

    @staticmethod
    def _normalized_words(text: str) -> list[str]:
        return [re.sub(r"[^\w]+", "", word.casefold()) for word in text.split()]

    @classmethod
    def _remove_overlap(
        cls,
        chunk: RetrievedChunk,
        selected_sources: Sequence[RetrievedChunk],
        selected_texts: Sequence[str],
    ) -> str:
        current_words = chunk.content.split()
        current_normalized = cls._normalized_words(chunk.content)
        best_overlap = 0

        for previous, previous_text in zip(
            selected_sources,
            selected_texts,
            strict=True,
        ):
            overlaps_in_time = max(previous.start_ms, chunk.start_ms) < min(
                previous.end_ms, chunk.end_ms
            )
            if previous.lesson_id != chunk.lesson_id or not overlaps_in_time:
                continue

            previous_normalized = cls._normalized_words(previous_text)
            limit = min(
                len(previous_normalized),
                len(current_normalized),
                MAX_OVERLAP_WORDS,
            )
            for overlap in range(limit, MIN_OVERLAP_WORDS - 1, -1):
                matching_words = (
                    previous_normalized[-overlap:] == current_normalized[:overlap]
                )
                all_words_valid = all(current_normalized[:overlap])
                if matching_words and all_words_valid:
                    best_overlap = max(best_overlap, overlap)
                    break

        return " ".join(current_words[best_overlap:]).strip()
