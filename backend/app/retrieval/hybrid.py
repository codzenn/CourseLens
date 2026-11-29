from collections.abc import Sequence
from math import isfinite
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.transcript_chunk_repository import TranscriptChunkRepository
from app.retrieval.schemas import RetrievedChunk
from app.retrieval.service import TranscriptRetrievalService


class HybridRetrievalConfig(BaseModel):
    """Candidate and reciprocal-rank-fusion configuration."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    top_k: int = Field(default=5, ge=1, le=100)
    candidate_pool_size: int = Field(default=40, ge=1, le=100)
    rrf_constant: int = Field(default=60, ge=1)
    dense_weight: float = Field(default=1.0, gt=0)
    lexical_weight: float = Field(default=1.0, gt=0)


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[RetrievedChunk]],
    weights: Sequence[float],
    *,
    rrf_constant: int = 60,
    top_k: int | None = None,
) -> list[RetrievedChunk]:
    """Fuse ranked result lists while retaining each chunk's source metadata."""

    if len(rankings) != len(weights) or not rankings:
        raise ValueError("Provide one positive weight for every non-empty ranking set.")
    if (
        isinstance(rrf_constant, bool)
        or not isinstance(rrf_constant, int)
        or rrf_constant < 1
    ):
        raise ValueError("rrf_constant must be a positive integer.")
    if top_k is not None and (
        isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1
    ):
        raise ValueError("top_k must be a positive integer when provided.")
    if any(
        isinstance(weight, bool)
        or not isinstance(weight, (int, float))
        or not isfinite(weight)
        or weight <= 0
        for weight in weights
    ):
        raise ValueError("RRF weights must be finite positive numbers.")

    chunks_by_id: dict[UUID, RetrievedChunk] = {}
    scores: dict[UUID, float] = {}

    for ranking, weight in zip(rankings, weights, strict=True):
        seen_in_ranking: set[UUID] = set()
        for position, chunk in enumerate(ranking, start=1):
            if chunk.chunk_id in seen_in_ranking:
                continue
            seen_in_ranking.add(chunk.chunk_id)
            existing = chunks_by_id.get(chunk.chunk_id)
            if existing is None:
                chunks_by_id[chunk.chunk_id] = chunk
            else:
                score_updates = {}
                for field in (
                    "distance",
                    "similarity",
                    "dense_rank",
                    "lexical_rank",
                    "lexical_score",
                    "reranker_score",
                ):
                    new_value = getattr(chunk, field)
                    old_value = getattr(existing, field)
                    if new_value is None:
                        continue
                    if old_value is None:
                        score_updates[field] = new_value
                    elif field in {"dense_rank", "lexical_rank", "distance"}:
                        score_updates[field] = min(old_value, new_value)
                    else:
                        score_updates[field] = max(old_value, new_value)
                chunks_by_id[chunk.chunk_id] = existing.model_copy(
                    update=score_updates,
                )
            scores[chunk.chunk_id] = scores.get(chunk.chunk_id, 0.0) + (
                weight / (rrf_constant + position)
            )

    fused = [
        chunk.model_copy(update={"fusion_score": scores[chunk_id]})
        for chunk_id, chunk in chunks_by_id.items()
    ]
    fused.sort(
        key=lambda chunk: (
            -(chunk.fusion_score or 0.0),
            str(chunk.chunk_id),
        )
    )
    return fused if top_k is None else fused[:top_k]


class HybridRetrievalService:
    """Combines the unchanged dense baseline with PostgreSQL lexical retrieval."""

    def __init__(
        self,
        dense_service: TranscriptRetrievalService,
        config: HybridRetrievalConfig | None = None,
        repository: type[TranscriptChunkRepository] | None = None,
    ) -> None:
        self.dense_service = dense_service
        self.config = config or HybridRetrievalConfig()
        self.repository = repository or dense_service.repository

    async def search_dense(
        self,
        session: AsyncSession,
        course_id: UUID,
        query: str,
        *,
        top_k: int | None = None,
        lesson_id: UUID | None = None,
    ) -> list[RetrievedChunk]:
        """Return the existing cosine baseline with rank metadata."""

        results = await self.dense_service.search(
            session=session,
            course_id=course_id,
            query=query,
            top_k=self.config.top_k if top_k is None else top_k,
            lesson_id=lesson_id,
        )
        return [
            chunk.model_copy(
                update={"dense_rank": chunk.dense_rank or rank},
            )
            for rank, chunk in enumerate(results, start=1)
        ]

    async def search_lexical(
        self,
        session: AsyncSession,
        course_id: UUID,
        query: str,
        *,
        top_k: int | None = None,
        lesson_id: UUID | None = None,
    ) -> list[RetrievedChunk]:
        return await self.repository.search_lexical(
            session=session,
            course_id=course_id,
            query=query,
            top_k=self.config.top_k if top_k is None else top_k,
            lesson_id=lesson_id,
        )

    async def search_hybrid(
        self,
        session: AsyncSession,
        course_id: UUID,
        query: str,
        *,
        top_k: int | None = None,
        candidate_pool_size: int | None = None,
        lesson_id: UUID | None = None,
    ) -> list[RetrievedChunk]:
        """Fuse dense and lexical candidates within the requested course."""

        limit = (
            self.config.candidate_pool_size
            if candidate_pool_size is None
            else candidate_pool_size
        )
        TranscriptChunkRepository._validate_top_k(limit)
        TranscriptChunkRepository._validate_top_k(
            self.config.top_k if top_k is None else top_k
        )
        dense_results = await self.search_dense(
            session,
            course_id,
            query,
            top_k=limit,
            lesson_id=lesson_id,
        )
        lexical_results = await self.search_lexical(
            session,
            course_id,
            query,
            top_k=limit,
            lesson_id=lesson_id,
        )
        return reciprocal_rank_fusion(
            (dense_results, lexical_results),
            (self.config.dense_weight, self.config.lexical_weight),
            rrf_constant=self.config.rrf_constant,
            top_k=self.config.top_k if top_k is None else top_k,
        )
