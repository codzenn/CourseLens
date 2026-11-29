import asyncio
from collections.abc import Awaitable, Callable
from itertools import islice
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.embeddings.service import QwenEmbeddingService
from app.ingestion.chunking import ChunkingConfig, TranscriptChunk, TranscriptChunker
from app.ingestion.models import ParsedTranscript
from app.models.transcript_chunk import TranscriptChunk as TranscriptChunkORM
from app.repositories.transcript_chunk_repository import TranscriptChunkRepository


class LessonIngestionService:
    """Chunks, embeds, and atomically persists one lesson transcript."""

    def __init__(
        self,
        embedding_service: QwenEmbeddingService,
        chunking_config: ChunkingConfig | None = None,
        batch_size: int | None = None,
        repository: type[TranscriptChunkRepository] = TranscriptChunkRepository,
    ) -> None:
        self.embedding_service = embedding_service
        self.chunking_config = chunking_config or ChunkingConfig()
        self.batch_size = (
            embedding_service.config.batch_size if batch_size is None else batch_size
        )
        self.repository = repository

        if (
            isinstance(self.batch_size, bool)
            or not isinstance(self.batch_size, int)
            or self.batch_size < 1
        ):
            raise ValueError("batch_size must be a positive integer.")

    def _chunk_transcript(self, transcript: ParsedTranscript) -> list[TranscriptChunk]:
        chunker = TranscriptChunker(
            token_counter=self.embedding_service.token_counter,
            config=self.chunking_config,
        )
        return chunker.chunk(transcript)

    async def ingest_lesson(
        self,
        session: AsyncSession,
        lesson_id: UUID,
        transcript: ParsedTranscript,
        progress_callback: Callable[[int], Awaitable[None]] | None = None,
    ) -> int:
        """Replace one lesson's chunks in a single transaction."""

        chunks = await asyncio.to_thread(self._chunk_transcript, transcript)
        if not chunks:
            raise ValueError("Transcript produced no chunks.")

        transaction = (
            session.begin_nested() if session.in_transaction() else session.begin()
        )

        async with transaction:
            await session.execute(
                delete(TranscriptChunkORM).where(
                    TranscriptChunkORM.lesson_id == lesson_id
                )
            )

            chunk_iterator = iter(chunks)
            processed = 0
            while batch := list(islice(chunk_iterator, self.batch_size)):
                embeddings = await asyncio.to_thread(
                    self.embedding_service.embed_documents,
                    [chunk.text for chunk in batch],
                )
                await self.repository.add_many(
                    session=session,
                    lesson_id=lesson_id,
                    chunks=batch,
                    embeddings=embeddings,
                )
                processed += len(batch)
                if progress_callback is not None:
                    await progress_callback(
                        min(95, 10 + round(85 * processed / len(chunks)))
                    )

        return len(chunks)
