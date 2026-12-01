import asyncio
import os
from types import SimpleNamespace
from uuid import uuid4

import numpy as np
import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.embeddings.config import EMBEDDING_DIMENSION
from app.ingestion.chunking import ChunkingConfig
from app.ingestion.parsers import parse_vtt
from app.ingestion.service import LessonIngestionService
from app.models import Course, Lesson, Section, TranscriptChunk
from app.repositories.transcript_chunk_repository import TranscriptChunkRepository
from app.retrieval.service import TranscriptRetrievalService

DATABASE_URL = os.getenv("COURSELENS_TEST_DATABASE_URL")


class IntegrationEmbeddingService:
    config = SimpleNamespace(batch_size=2)

    def __init__(self, fail_on_call: int | None = None):
        self.fail_on_call = fail_on_call
        self.calls = 0

    @property
    def token_counter(self):
        class WhitespaceTokenCounter:
            @staticmethod
            def count_tokens(value: str) -> int:
                return len(value.split())

        return WhitespaceTokenCounter()

    @staticmethod
    def _vector_for(text_value: str) -> np.ndarray:
        vector = np.zeros(EMBEDDING_DIMENSION, dtype=np.float32)
        if "relevant" in text_value:
            vector[0] = 1.0
        elif "similar" in text_value:
            vector[0] = 0.8
            vector[1] = 0.6
        else:
            vector[1] = 1.0
        return vector

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        self.calls += 1
        if self.calls == self.fail_on_call:
            raise RuntimeError("controlled embedding failure")
        return np.stack([self._vector_for(value) for value in texts])

    def embed_query(self, query: str) -> np.ndarray:
        assert query == "Find relevant retrieval passages"
        return self._vector_for("relevant")


def _transcript():
    return parse_vtt(
        """WEBVTT

source-relevant
00:00:00.000 --> 00:00:00.200 align:start
relevant passage for retrieval.

source-similar
00:00:01.000 --> 00:00:01.200
similar passage for retrieval.

source-unrelated
00:00:02.000 --> 00:00:02.200
unrelated passage for retrieval.
"""
    )


def _ingestion_service(embeddings, batch_size=None):
    return LessonIngestionService(
        embedding_service=embeddings,
        chunking_config=ChunkingConfig(
            target_tokens=4,
            max_tokens=5,
            overlap_tokens=0,
            max_duration_ms=500,
        ),
        batch_size=batch_size,
    )


@pytest.mark.skipif(
    not DATABASE_URL,
    reason="Set COURSELENS_TEST_DATABASE_URL to run real PostgreSQL integration tests",
)
def test_postgresql_ingestion_round_trip_course_isolation_and_atomic_rollback():
    async def run_test():
        engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)
        try:
            async with engine.connect() as connection:
                outer_transaction = await connection.begin()
                session = AsyncSession(
                    bind=connection,
                    expire_on_commit=False,
                    join_transaction_mode="create_savepoint",
                )
                course_ids = []
                try:
                    postgres_version, pgvector_version = (
                        await session.execute(
                            text(
                                "SELECT current_setting('server_version_num')::int, "
                                "(SELECT extversion FROM pg_extension "
                                "WHERE extname = 'vector')"
                            )
                        )
                    ).one()
                    assert postgres_version // 10000 == 17
                    assert pgvector_version == "0.8.7"

                    course_a = Course(title="Integration course A")
                    course_b = Course(title="Integration course B")
                    section_a = Section(
                        course=course_a,
                        title="Section A",
                        position=0,
                    )
                    section_b = Section(
                        course=course_b,
                        title="Section B",
                        position=0,
                    )
                    lesson_a = Lesson(
                        section=section_a,
                        title="Lesson A",
                        position=0,
                        original_filename="lesson-a.vtt",
                        source_format="vtt",
                    )
                    lesson_b = Lesson(
                        section=section_b,
                        title="Lesson B",
                        position=0,
                        original_filename="lesson-b.vtt",
                        source_format="vtt",
                    )
                    session.add_all([course_a, course_b])
                    await session.flush()
                    course_ids = [course_a.id, course_b.id]

                    embeddings = IntegrationEmbeddingService()
                    assert (
                        await _ingestion_service(embeddings).ingest_lesson(
                            session,
                            lesson_a.id,
                            _transcript(),
                        )
                        == 3
                    )
                    await _ingestion_service(
                        IntegrationEmbeddingService()
                    ).ingest_lesson(
                        session,
                        lesson_b.id,
                        _transcript(),
                    )

                    stored_chunks = (
                        (
                            await session.execute(
                                select(TranscriptChunk)
                                .where(TranscriptChunk.lesson_id == lesson_a.id)
                                .order_by(TranscriptChunk.chunk_index)
                            )
                        )
                        .scalars()
                        .all()
                    )
                    assert len(stored_chunks) == 3
                    assert np.allclose(
                        stored_chunks[0].embedding,
                        embeddings._vector_for("relevant"),
                    )
                    assert (
                        stored_chunks[0].chunk_metadata["source_cues"][0]["identifier"]
                        == "source-relevant"
                    )

                    index_definition = (
                        await session.execute(
                            text(
                                "SELECT indexdef FROM pg_indexes "
                                "WHERE indexname = "
                                "'ix_transcript_chunks_embedding_hnsw'"
                            )
                        )
                    ).scalar_one()
                    assert "USING hnsw" in index_definition
                    assert "vector_cosine_ops" in index_definition

                    lexical_index_definition = (
                        await session.execute(
                            text(
                                "SELECT indexdef FROM pg_indexes "
                                "WHERE indexname = "
                                "'ix_transcript_chunks_content_fts_gin'"
                            )
                        )
                    ).scalar_one()
                    assert "using gin" in lexical_index_definition.casefold()
                    assert "to_tsvector" in lexical_index_definition

                    retrieval = TranscriptRetrievalService(
                        embedding_service=embeddings,
                    )
                    ranked = await retrieval.search(
                        session=session,
                        course_id=course_a.id,
                        query="Find relevant retrieval passages",
                        top_k=10,
                    )
                    assert [chunk.content for chunk in ranked] == [
                        "relevant passage for retrieval.",
                        "similar passage for retrieval.",
                        "unrelated passage for retrieval.",
                    ]
                    assert [chunk.course_id for chunk in ranked] == [
                        course_a.id,
                        course_a.id,
                        course_a.id,
                    ]
                    assert [chunk.similarity for chunk in ranked] == pytest.approx(
                        [1.0, 0.8, 0.0]
                    )
                    lexical_ranked = await TranscriptChunkRepository.search_lexical(
                        session=session,
                        course_id=course_a.id,
                        query="relevant passage",
                        top_k=10,
                    )
                    assert [chunk.content for chunk in lexical_ranked] == [
                        "relevant passage for retrieval."
                    ]
                    assert all(
                        chunk.course_id == course_a.id for chunk in lexical_ranked
                    )
                    assert (
                        await TranscriptChunkRepository.search_lexical(
                            session=session,
                            course_id=course_a.id,
                            query="relevant passage",
                            lesson_id=lesson_b.id,
                        )
                        == []
                    )
                    assert (
                        await TranscriptChunkRepository.search_similar(
                            session,
                            course_id=uuid4(),
                            query_embedding=embeddings.embed_query(
                                "Find relevant retrieval passages"
                            ),
                        )
                        == []
                    )
                    assert (
                        await TranscriptChunkRepository.search_similar(
                            session,
                            course_id=course_a.id,
                            query_embedding=embeddings.embed_query(
                                "Find relevant retrieval passages"
                            ),
                            lesson_id=lesson_b.id,
                        )
                        == []
                    )

                    failing_embeddings = IntegrationEmbeddingService(fail_on_call=2)
                    with pytest.raises(RuntimeError, match="controlled"):
                        await _ingestion_service(
                            failing_embeddings,
                            batch_size=1,
                        ).ingest_lesson(
                            session,
                            lesson_a.id,
                            _transcript(),
                        )

                    remaining = (
                        (
                            await session.execute(
                                select(TranscriptChunk)
                                .where(TranscriptChunk.lesson_id == lesson_a.id)
                                .order_by(TranscriptChunk.chunk_index)
                            )
                        )
                        .scalars()
                        .all()
                    )
                    assert [chunk.content for chunk in remaining] == [
                        "relevant passage for retrieval.",
                        "similar passage for retrieval.",
                        "unrelated passage for retrieval.",
                    ]
                finally:
                    await session.close()
                    await outer_transaction.rollback()
                if course_ids:
                    remaining_courses = (
                        (
                            await connection.execute(
                                select(Course.id).where(Course.id.in_(course_ids))
                            )
                        )
                        .scalars()
                        .all()
                    )
                    assert remaining_courses == []
                    await connection.rollback()
        finally:
            await engine.dispose()

    asyncio.run(run_test())
