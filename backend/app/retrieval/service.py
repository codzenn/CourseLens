import asyncio
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.embeddings.service import QwenEmbeddingService
from app.repositories.transcript_chunk_repository import TranscriptChunkRepository
from app.retrieval.config import RetrievalConfig
from app.retrieval.schemas import RetrievedChunk


class TranscriptRetrievalService:
    """Embeds questions and searches only within the requested course."""

    def __init__(
        self,
        embedding_service: QwenEmbeddingService,
        config: RetrievalConfig | None = None,
        repository: type[TranscriptChunkRepository] = TranscriptChunkRepository,
    ) -> None:
        self.embedding_service = embedding_service
        self.config = config or RetrievalConfig()
        self.repository = repository

    async def search(
        self,
        session: AsyncSession,
        course_id: UUID,
        query: str,
        top_k: int | None = None,
        lesson_id: UUID | None = None,
    ) -> list[RetrievedChunk]:
        """Return cosine-ranked chunks scoped to a course and optional lesson."""

        query_embedding = await asyncio.to_thread(
            self.embedding_service.embed_query,
            query,
        )
        results = await self.repository.search_similar(
            session=session,
            course_id=course_id,
            query_embedding=query_embedding,
            top_k=self.config.top_k if top_k is None else top_k,
            lesson_id=lesson_id,
        )

        if self.config.min_similarity is None:
            return results

        return [
            result
            for result in results
            if result.similarity is not None
            and result.similarity >= self.config.min_similarity
        ]
