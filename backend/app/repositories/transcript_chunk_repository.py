import re
from collections.abc import Sequence
from uuid import UUID

import numpy as np
from numpy.typing import NDArray
from sqlalchemy import case, func, literal, literal_column, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.chunking.models import (
    TranscriptChunk as ChunkData,
)
from app.models import Course, Lesson, Section
from app.models.transcript_chunk import (
    EMBEDDING_DIMENSION,
)
from app.models.transcript_chunk import (
    TranscriptChunk as TranscriptChunkORM,
)
from app.retrieval.schemas import RetrievedChunk


class TranscriptChunkRepository:
    """Handles transcript chunk persistence and vector retrieval."""

    MAX_TOP_K = 100
    FTS_LANGUAGE = literal_column("'english'")
    IDENTIFIER_TOKEN_PATTERN = re.compile(r"[\w./+-]+", re.UNICODE)

    @staticmethod
    def _validate_embeddings(
        embeddings: NDArray[np.float32],
        expected_count: int,
    ) -> NDArray[np.float32]:
        """Validate embedding dimensions and numerical values."""

        vectors = np.asarray(
            embeddings,
            dtype=np.float32,
        )

        expected_shape = (
            expected_count,
            EMBEDDING_DIMENSION,
        )

        if vectors.shape != expected_shape:
            raise ValueError(
                f"Expected embedding shape {expected_shape}, received {vectors.shape}."
            )

        if not np.isfinite(vectors).all():
            raise ValueError("Embeddings contain invalid numerical values.")

        norms = np.linalg.norm(
            vectors.astype(np.float64),
            axis=1,
        )

        if np.any(norms <= 0):
            raise ValueError("Embeddings cannot contain zero-length vectors.")

        if not np.allclose(norms, 1.0, rtol=1e-5, atol=1e-6):
            raise ValueError("Embeddings must be L2-normalized.")

        return vectors

    @staticmethod
    def _validate_query_embedding(
        query_embedding: Sequence[float] | NDArray[np.float32],
    ) -> list[float]:
        """Validate and convert a query embedding."""

        try:
            vector = np.asarray(
                query_embedding,
                dtype=np.float32,
            )
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "Query embedding must contain valid numeric values."
            ) from exc

        expected_shape = (EMBEDDING_DIMENSION,)

        if vector.shape != expected_shape:
            raise ValueError(
                f"Expected query embedding shape {expected_shape}, "
                f"received {vector.shape}."
            )

        if not np.isfinite(vector).all():
            raise ValueError("Query embedding contains invalid numerical values.")

        norm = np.linalg.norm(vector.astype(np.float64))

        if norm <= 0:
            raise ValueError("Query embedding cannot be a zero-length vector.")

        return vector.tolist()

    @classmethod
    def _validate_top_k(cls, top_k: int) -> None:
        """Validate the requested retrieval result count."""

        if (
            isinstance(top_k, bool)
            or not isinstance(top_k, int)
            or not 1 <= top_k <= cls.MAX_TOP_K
        ):
            raise ValueError(f"top_k must be an integer between 1 and {cls.MAX_TOP_K}.")

    @staticmethod
    def _validate_scope(course_id: UUID, lesson_id: UUID | None) -> None:
        if not isinstance(course_id, UUID):
            raise TypeError("course_id must be a UUID.")

        if lesson_id is not None and not isinstance(lesson_id, UUID):
            raise TypeError("lesson_id must be a UUID when provided.")

    @classmethod
    async def add_many(
        cls,
        session: AsyncSession,
        lesson_id: UUID,
        chunks: Sequence[ChunkData],
        embeddings: NDArray[np.float32],
    ) -> list[TranscriptChunkORM]:
        """
        Persist transcript chunks and their embeddings.

        The method flushes changes but does not commit.
        Transaction ownership remains with the caller.
        """

        if not chunks:
            raise ValueError("At least one transcript chunk is required.")

        vectors = cls._validate_embeddings(
            embeddings=embeddings,
            expected_count=len(chunks),
        )

        chunk_indexes = [chunk.chunk_index for chunk in chunks]

        if len(chunk_indexes) != len(set(chunk_indexes)):
            raise ValueError("Transcript chunk indexes must be unique.")

        db_chunks = []

        for chunk, vector in zip(
            chunks,
            vectors,
            strict=True,
        ):
            db_chunk = TranscriptChunkORM(
                lesson_id=lesson_id,
                chunk_index=chunk.chunk_index,
                content=chunk.text,
                start_ms=chunk.start_ms,
                end_ms=chunk.end_ms,
                token_count=chunk.token_count,
                source_cue_sequences=chunk.source_cue_sequences,
                chunk_metadata=chunk.chunk_metadata,
                embedding=vector.tolist(),
            )

            db_chunks.append(db_chunk)

        session.add_all(db_chunks)

        await session.flush()

        return db_chunks

    @classmethod
    async def search_similar(
        cls,
        session: AsyncSession,
        course_id: UUID,
        query_embedding: Sequence[float] | NDArray[np.float32],
        top_k: int = 5,
        lesson_id: UUID | None = None,
    ) -> list[RetrievedChunk]:
        """
        Retrieve the most similar transcript chunks using cosine distance.

        Course filtering is mandatory.
        Lesson filtering is optional.

        Results are ordered by ascending cosine distance.
        """

        cls._validate_scope(course_id, lesson_id)
        cls._validate_top_k(top_k)

        query_vector = cls._validate_query_embedding(query_embedding)

        distance_expression = TranscriptChunkORM.embedding.cosine_distance(query_vector)

        statement = (
            select(
                TranscriptChunkORM.id.label("chunk_id"),
                TranscriptChunkORM.content.label("content"),
                TranscriptChunkORM.start_ms.label("start_ms"),
                TranscriptChunkORM.end_ms.label("end_ms"),
                TranscriptChunkORM.token_count.label("token_count"),
                TranscriptChunkORM.source_cue_sequences.label("source_cue_sequences"),
                TranscriptChunkORM.chunk_metadata.label("chunk_metadata"),
                Course.id.label("course_id"),
                Course.title.label("course_title"),
                Section.id.label("section_id"),
                Section.title.label("section_title"),
                Lesson.id.label("lesson_id"),
                Lesson.title.label("lesson_title"),
                distance_expression.label("distance"),
            )
            .select_from(TranscriptChunkORM)
            .join(
                Lesson,
                TranscriptChunkORM.lesson_id == Lesson.id,
            )
            .join(
                Section,
                Lesson.section_id == Section.id,
            )
            .join(
                Course,
                Section.course_id == Course.id,
            )
            .where(Course.id == course_id)
            .order_by(distance_expression.asc())
            .limit(top_k)
        )

        if lesson_id is not None:
            statement = statement.where(Lesson.id == lesson_id)

        result = await session.execute(statement)

        rows = result.mappings().all()

        retrieved_chunks = []

        for rank, row in enumerate(rows, start=1):
            distance = float(row["distance"])
            similarity = max(
                -1.0,
                min(1.0, 1.0 - distance),
            )

            retrieved_chunks.append(
                RetrievedChunk(
                    chunk_id=row["chunk_id"],
                    content=row["content"],
                    start_ms=row["start_ms"],
                    end_ms=row["end_ms"],
                    token_count=row["token_count"],
                    source_cue_sequences=row["source_cue_sequences"],
                    chunk_metadata=row["chunk_metadata"],
                    course_id=row["course_id"],
                    course_title=row["course_title"],
                    section_id=row["section_id"],
                    section_title=row["section_title"],
                    lesson_id=row["lesson_id"],
                    lesson_title=row["lesson_title"],
                    distance=distance,
                    similarity=similarity,
                    dense_rank=rank,
                )
            )

        return retrieved_chunks

    @classmethod
    def _exact_identifier_terms(cls, query: str) -> list[str]:
        terms = cls.IDENTIFIER_TOKEN_PATTERN.findall(query)
        return list(
            dict.fromkeys(
                term
                for term in terms
                if len(term) > 1
                and (
                    any(character.isdigit() for character in term)
                    or any(character in "._/+-" for character in term)
                    or term.isupper()
                    or any(character.isupper() for character in term[1:])
                )
            )
        )

    @staticmethod
    def _escape_like_term(term: str) -> str:
        return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    @classmethod
    async def search_lexical(
        cls,
        session: AsyncSession,
        course_id: UUID,
        query: str,
        top_k: int = 5,
        lesson_id: UUID | None = None,
    ) -> list[RetrievedChunk]:
        """Retrieve course-scoped chunks with English FTS and exact identifiers."""

        cls._validate_scope(course_id, lesson_id)
        cls._validate_top_k(top_k)
        if not isinstance(query, str) or not query.strip():
            raise ValueError("A non-empty lexical search query is required.")

        normalized_query = query.strip()
        document_vector = func.to_tsvector(
            cls.FTS_LANGUAGE,
            TranscriptChunkORM.content,
        )
        search_query = func.plainto_tsquery(cls.FTS_LANGUAGE, normalized_query)
        fts_match = document_vector.op("@@")(search_query)
        fts_score = func.ts_rank_cd(document_vector, search_query)

        exact_terms = cls._exact_identifier_terms(normalized_query)
        exact_matches = [
            TranscriptChunkORM.content.ilike(
                f"%{cls._escape_like_term(term)}%",
                escape="\\",
            )
            for term in exact_terms
        ]
        exact_match = or_(*exact_matches) if exact_matches else literal(False)
        lexical_score = (
            case(
                (exact_match, literal(1.0)),
                else_=literal(0.0),
            )
            + fts_score
        )

        statement = (
            select(
                TranscriptChunkORM.id.label("chunk_id"),
                TranscriptChunkORM.content.label("content"),
                TranscriptChunkORM.start_ms.label("start_ms"),
                TranscriptChunkORM.end_ms.label("end_ms"),
                TranscriptChunkORM.token_count.label("token_count"),
                TranscriptChunkORM.source_cue_sequences.label("source_cue_sequences"),
                TranscriptChunkORM.chunk_metadata.label("chunk_metadata"),
                Course.id.label("course_id"),
                Course.title.label("course_title"),
                Section.id.label("section_id"),
                Section.title.label("section_title"),
                Lesson.id.label("lesson_id"),
                Lesson.title.label("lesson_title"),
                lexical_score.label("lexical_score"),
            )
            .select_from(TranscriptChunkORM)
            .join(Lesson, TranscriptChunkORM.lesson_id == Lesson.id)
            .join(Section, Lesson.section_id == Section.id)
            .join(Course, Section.course_id == Course.id)
            .where(
                Course.id == course_id,
                or_(fts_match, exact_match),
            )
            .order_by(
                exact_match.desc(),
                fts_score.desc(),
                TranscriptChunkORM.id.asc(),
            )
            .limit(top_k)
        )
        if lesson_id is not None:
            statement = statement.where(Lesson.id == lesson_id)

        result = await session.execute(statement)
        rows = result.mappings().all()
        return [
            RetrievedChunk(
                chunk_id=row["chunk_id"],
                content=row["content"],
                start_ms=row["start_ms"],
                end_ms=row["end_ms"],
                token_count=row["token_count"],
                source_cue_sequences=row["source_cue_sequences"],
                chunk_metadata=row["chunk_metadata"],
                course_id=row["course_id"],
                course_title=row["course_title"],
                section_id=row["section_id"],
                section_title=row["section_title"],
                lesson_id=row["lesson_id"],
                lesson_title=row["lesson_title"],
                lexical_score=float(row["lexical_score"]),
                lexical_rank=rank,
            )
            for rank, row in enumerate(rows, start=1)
        ]
