import asyncio
from uuid import uuid4

from sqlalchemy.dialects import postgresql

from app.models.transcript_chunk import TranscriptChunk as TranscriptChunkORM
from app.repositories.transcript_chunk_repository import TranscriptChunkRepository
from app.retrieval.hybrid import reciprocal_rank_fusion
from app.retrieval.schemas import RetrievedChunk


def make_chunk(
    *,
    similarity: float | None = None,
    dense_rank: int | None = None,
    lexical_rank: int | None = None,
    lexical_score: float | None = None,
) -> RetrievedChunk:
    content = "Qwen3-Embedding-0.6B produces a normalized vector."
    return RetrievedChunk(
        chunk_id=uuid4(),
        course_id=uuid4(),
        course_title="Course",
        section_id=uuid4(),
        section_title="Section",
        lesson_id=uuid4(),
        lesson_title="Lesson",
        content=content,
        start_ms=1_000,
        end_ms=2_000,
        token_count=len(content.split()),
        source_cue_sequences=[1],
        chunk_metadata={"source_cues": [{"identifier": "cue-1"}]},
        distance=None if similarity is None else 1.0 - similarity,
        similarity=similarity,
        dense_rank=dense_rank,
        lexical_rank=lexical_rank,
        lexical_score=lexical_score,
    )


def test_rrf_combines_rankings_with_weights_and_merges_scores():
    first, shared, lexical_only = make_chunk(), make_chunk(similarity=0.8), make_chunk()
    dense_shared = shared.model_copy(update={"dense_rank": 2})
    lexical_shared = shared.model_copy(
        update={"dense_rank": None, "similarity": None, "distance": None},
    ).model_copy(update={"lexical_rank": 1, "lexical_score": 1.2})
    lexical_only = lexical_only.model_copy(
        update={"lexical_rank": 2, "lexical_score": 0.4},
    )

    fused = reciprocal_rank_fusion(
        ([first, dense_shared], [lexical_shared, lexical_only]),
        (1.0, 2.0),
        rrf_constant=10,
    )

    assert [chunk.chunk_id for chunk in fused] == [
        shared.chunk_id,
        lexical_only.chunk_id,
        first.chunk_id,
    ]
    assert fused[0].dense_rank == 2
    assert fused[0].lexical_rank == 1
    assert fused[0].lexical_score == 1.2
    assert fused[0].similarity == 0.8
    assert fused[0].fusion_score > fused[1].fusion_score


def test_rrf_deduplicates_repeated_chunk_ids_within_each_ranking():
    chunk = make_chunk(dense_rank=1)
    duplicate = chunk.model_copy(update={"dense_rank": 2})

    fused = reciprocal_rank_fusion(([chunk, duplicate],), (1.0,))

    assert len(fused) == 1
    assert fused[0].fusion_score == 1 / 61


def test_lexical_identifier_terms_preserve_technical_tokens():
    terms = TranscriptChunkRepository._exact_identifier_terms(
        "Qwen3-Embedding-0.6B and C++ with BM25"
    )

    assert "Qwen3-Embedding-0.6B" in terms
    assert "C++" in terms
    assert "BM25" in terms


class FakeMappings:
    def all(self):
        return [
            {
                "chunk_id": uuid4(),
                "content": "Qwen3-Embedding-0.6B produces normalized vectors.",
                "start_ms": 1_000,
                "end_ms": 2_000,
                "token_count": 5,
                "source_cue_sequences": [1],
                "chunk_metadata": {},
                "course_id": uuid4(),
                "course_title": "Course",
                "section_id": uuid4(),
                "section_title": "Section",
                "lesson_id": uuid4(),
                "lesson_title": "Lesson",
                "lexical_score": 1.25,
            }
        ]


class FakeResult:
    @staticmethod
    def mappings():
        return FakeMappings()


class FakeSession:
    statement = None

    async def execute(self, statement):
        self.statement = statement
        return FakeResult()


def test_lexical_search_returns_ranked_metadata_and_enforces_scope():
    session = FakeSession()
    course_id = uuid4()
    lesson_id = uuid4()
    results = asyncio.run(
        TranscriptChunkRepository.search_lexical(
            session=session,
            course_id=course_id,
            lesson_id=lesson_id,
            query="Qwen3-Embedding-0.6B",
            top_k=7,
        )
    )
    compiled = str(session.statement.compile(dialect=postgresql.dialect()))

    assert len(results) == 1
    assert results[0].lexical_rank == 1
    assert results[0].lexical_score == 1.25
    assert results[0].similarity is None
    assert "to_tsvector('english', transcript_chunks.content)" in compiled
    assert "plainto_tsquery('english'" in compiled
    assert "courses.id" in compiled
    assert "lessons.id" in compiled
    assert "ILIKE" in compiled
    assert session.statement._limit_clause.value == 7


def test_transcript_model_declares_english_fts_gin_index():
    indexes = {index.name: index for index in TranscriptChunkORM.__table__.indexes}

    index = indexes["ix_transcript_chunks_content_fts_gin"]
    assert index.dialect_options["postgresql"]["using"] == "gin"


def test_rrf_rejects_mismatched_or_invalid_weights():
    chunk = make_chunk(similarity=0.5)

    for rankings, weights in [
        (([chunk],), ()),
        (([chunk],), (0.0,)),
        (([chunk],), (float("nan"),)),
    ]:
        try:
            reciprocal_rank_fusion(rankings, weights)
        except ValueError:
            continue
        raise AssertionError("Invalid fusion configuration should fail.")


def test_lexical_search_statement_keeps_course_filter_when_lesson_is_absent():
    session = FakeSession()
    asyncio.run(
        TranscriptChunkRepository.search_lexical(
            session=session,
            course_id=uuid4(),
            query="cosine distance",
        )
    )

    compiled = str(session.statement.compile(dialect=postgresql.dialect()))
    assert "courses.id =" in compiled
    assert "lessons.id =" not in compiled
