from collections.abc import Awaitable, Callable, Sequence
from time import perf_counter
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.answering.models import ConversationMessage, GroundedAnswer
from app.answering.service import RAGAnswerService
from app.observability.traces import (
    RetrievalTraceChunk,
    RetrievalTraceRecord,
    TraceSink,
)
from app.retrieval.errors import RetrievalScopeError
from app.retrieval.hybrid import (
    HybridRetrievalService,
    reciprocal_rank_fusion,
)
from app.retrieval.query import QueryTransformer, normalize_query
from app.retrieval.reranker import Reranker
from app.retrieval.schemas import RetrievedChunk

RetrievalStrategy = Literal["dense", "lexical", "hybrid"]


class AdvancedRetrievalConfig(BaseModel):
    """Controls strategy, reranking, and bounded corrective attempts."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    strategy: RetrievalStrategy = "hybrid"
    top_k: int = Field(default=5, ge=1, le=100)
    candidate_pool_size: int = Field(default=40, ge=1, le=100)
    reranking_enabled: bool = False
    max_correction_attempts: int = Field(default=1, ge=0, le=2)
    minimum_evidence_similarity: float | None = Field(
        default=None,
        ge=-1.0,
        le=1.0,
    )
    minimum_reranker_score: float | None = None


class AdvancedRetrievalResult(BaseModel):
    """Ranked evidence and timings for one bounded retrieval operation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    course_id: UUID
    original_query: str
    search_queries: list[str]
    strategy: RetrievalStrategy
    chunks: list[RetrievedChunk]
    query_transformation_latency_ms: float = Field(ge=0)
    retrieval_latency_ms: float = Field(ge=0)
    reranking_latency_ms: float = Field(ge=0)
    correction_attempts: int = Field(ge=0)
    evidence_sufficient: bool
    query_input_tokens: int | None = Field(default=None, ge=0)
    query_output_tokens: int | None = Field(default=None, ge=0)


class AdvancedRAGAnswer(BaseModel):
    """Grounded answer paired with the retrieval evidence and diagnostics."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    retrieval: AdvancedRetrievalResult
    answer: GroundedAnswer


class AdvancedRetrievalService:
    """Coordinates transformed queries, retrieval, reranking and correction."""

    def __init__(
        self,
        hybrid_service: HybridRetrievalService,
        *,
        config: AdvancedRetrievalConfig | None = None,
        query_transformer: QueryTransformer | None = None,
        reranker: Reranker | None = None,
        trace_sink: TraceSink | None = None,
    ) -> None:
        self.hybrid_service = hybrid_service
        self.config = config or AdvancedRetrievalConfig()
        self.query_transformer = query_transformer or QueryTransformer(enabled=False)
        self.reranker = reranker
        self.trace_sink = trace_sink
        if self.config.reranking_enabled and self.reranker is None:
            raise ValueError("A reranker is required when reranking is enabled.")

    async def retrieve(
        self,
        session: AsyncSession,
        course_id: UUID,
        query: str,
        *,
        lesson_id: UUID | None = None,
        conversation_history: Sequence[ConversationMessage] = (),
    ) -> AdvancedRetrievalResult:
        normalized = normalize_query(query)
        transform_started = perf_counter()
        query_plan = await self.query_transformer.transform(
            normalized,
            conversation_history,
        )
        query_transform_latency_ms = (perf_counter() - transform_started) * 1_000
        query_input_tokens = query_plan.provider_input_tokens
        query_output_tokens = query_plan.provider_output_tokens
        retrieval_started = perf_counter()
        reranking_latency_ms = 0.0
        attempts = 0
        queries_seen: set[str] = set()
        search_queries_executed: list[str] = []
        rankings: list[list[RetrievedChunk]] = []
        final_chunks: list[RetrievedChunk] = []
        evidence_sufficient = False
        current_plan = query_plan

        while attempts <= self.config.max_correction_attempts:
            attempt_queries = [
                value
                for value in current_plan.search_queries
                if value.casefold() not in queries_seen
            ]
            if not attempt_queries:
                break

            attempts += 1
            for search_query in attempt_queries:
                queries_seen.add(search_query.casefold())
                search_queries_executed.append(search_query)
                rankings.append(
                    await self._search(
                        session,
                        course_id,
                        search_query,
                        lesson_id,
                    )
                )

            combined = (
                rankings[0]
                if len(rankings) == 1
                else reciprocal_rank_fusion(
                    rankings,
                    [1.0] * len(rankings),
                    rrf_constant=self.hybrid_service.config.rrf_constant,
                    top_k=self.config.candidate_pool_size,
                )
            )
            if self.config.reranking_enabled:
                assert self.reranker is not None
                rerank_started = perf_counter()
                combined = await self.reranker.rerank(
                    normalized,
                    combined[: self.config.candidate_pool_size],
                    top_k=self.config.candidate_pool_size,
                )
                reranking_latency_ms += (perf_counter() - rerank_started) * 1_000

            final_chunks = combined[: self.config.top_k]
            evidence_sufficient = self._has_sufficient_evidence(final_chunks)
            if evidence_sufficient or attempts > self.config.max_correction_attempts:
                break

            correction_started = perf_counter()
            current_plan = await self.query_transformer.rewrite_for_retrieval(
                normalized,
                conversation_history,
            )
            if current_plan.provider_input_tokens is not None:
                query_input_tokens = (
                    query_input_tokens or 0
                ) + current_plan.provider_input_tokens
            if current_plan.provider_output_tokens is not None:
                query_output_tokens = (
                    query_output_tokens or 0
                ) + current_plan.provider_output_tokens
            query_transform_latency_ms += (perf_counter() - correction_started) * 1_000

        retrieval_latency_ms = (perf_counter() - retrieval_started) * 1_000
        return AdvancedRetrievalResult(
            course_id=course_id,
            original_query=query,
            search_queries=search_queries_executed,
            strategy=self.config.strategy,
            chunks=final_chunks,
            query_transformation_latency_ms=query_transform_latency_ms,
            retrieval_latency_ms=retrieval_latency_ms,
            reranking_latency_ms=reranking_latency_ms,
            correction_attempts=max(0, attempts - 1),
            evidence_sufficient=evidence_sufficient,
            query_input_tokens=query_input_tokens,
            query_output_tokens=query_output_tokens,
        )

    async def answer(
        self,
        session: AsyncSession,
        course_id: UUID,
        query: str,
        answer_service: RAGAnswerService,
        *,
        lesson_id: UUID | None = None,
        conversation_history: Sequence[ConversationMessage] = (),
        after_retrieval: Callable[[], Awaitable[None]] | None = None,
    ) -> AdvancedRAGAnswer:
        retrieval = await self.retrieve(
            session,
            course_id,
            query,
            lesson_id=lesson_id,
            conversation_history=conversation_history,
        )
        if after_retrieval is not None:
            await after_retrieval()
        telemetry: dict[str, object] = {}
        answer = await answer_service.generate(
            query=query,
            retrieved_chunks=retrieval.chunks if retrieval.evidence_sufficient else [],
            conversation_history=conversation_history,
            telemetry=telemetry,
        )
        if self.trace_sink is not None:
            record = RetrievalTraceRecord(
                course_id=course_id,
                original_query=query,
                rewritten_queries=[
                    search_query
                    for search_query in retrieval.search_queries
                    if search_query.casefold() != normalize_query(query).casefold()
                ],
                retrieved_chunks=[
                    RetrievalTraceChunk(
                        chunk_id=chunk.chunk_id,
                        dense_rank=chunk.dense_rank,
                        dense_similarity=chunk.similarity,
                        lexical_rank=chunk.lexical_rank,
                        lexical_score=chunk.lexical_score,
                        fusion_score=chunk.fusion_score,
                        reranker_score=chunk.reranker_score,
                    )
                    for chunk in retrieval.chunks
                ],
                query_transformation_latency_ms=(
                    retrieval.query_transformation_latency_ms
                ),
                retrieval_latency_ms=retrieval.retrieval_latency_ms,
                reranking_latency_ms=retrieval.reranking_latency_ms,
                query_input_tokens=retrieval.query_input_tokens,
                query_output_tokens=retrieval.query_output_tokens,
                **telemetry,
            )
            await self.trace_sink.emit(record)
        return AdvancedRAGAnswer(retrieval=retrieval, answer=answer)

    async def _search(
        self,
        session: AsyncSession,
        course_id: UUID,
        query: str,
        lesson_id: UUID | None,
    ) -> list[RetrievedChunk]:
        if self.config.strategy == "dense":
            results = await self.hybrid_service.search_dense(
                session,
                course_id,
                query,
                top_k=self.config.candidate_pool_size,
                lesson_id=lesson_id,
            )
        elif self.config.strategy == "lexical":
            results = await self.hybrid_service.search_lexical(
                session,
                course_id,
                query,
                top_k=self.config.candidate_pool_size,
                lesson_id=lesson_id,
            )
        else:
            results = await self.hybrid_service.search_hybrid(
                session,
                course_id,
                query,
                top_k=self.config.candidate_pool_size,
                candidate_pool_size=self.config.candidate_pool_size,
                lesson_id=lesson_id,
            )

        if any(
            chunk.course_id != course_id
            or lesson_id is not None
            and chunk.lesson_id != lesson_id
            for chunk in results
        ):
            raise RetrievalScopeError(
                "Retriever returned a chunk outside the requested course or lesson."
            )
        return results

    def _has_sufficient_evidence(self, chunks: Sequence[RetrievedChunk]) -> bool:
        if not chunks:
            return False
        if (
            self.config.minimum_evidence_similarity is None
            and self.config.minimum_reranker_score is None
        ):
            return True
        return any(
            (
                self.config.minimum_evidence_similarity is not None
                and chunk.similarity is not None
                and chunk.similarity >= self.config.minimum_evidence_similarity
            )
            or (
                self.config.minimum_reranker_score is not None
                and chunk.reranker_score is not None
                and chunk.reranker_score >= self.config.minimum_reranker_score
            )
            for chunk in chunks
        )
