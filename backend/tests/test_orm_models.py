from pgvector.sqlalchemy import VECTOR
from sqlalchemy import inspect
from sqlalchemy.orm import configure_mappers

from app.db.base import Base
from app.models import Course, Lesson, Section, TranscriptChunk


def test_all_orm_models_are_registered():
    expected_tables = {
        "courses",
        "sections",
        "lessons",
        "transcript_chunks",
        "ingestion_jobs",
        "conversations",
        "chat_messages",
    }

    assert expected_tables.issubset(Base.metadata.tables.keys())


def test_course_relationships_are_configured():
    configure_mappers()

    course_relationships = inspect(Course).relationships

    assert course_relationships["sections"].back_populates == "course"


def test_section_relationships_are_configured():
    configure_mappers()

    section_relationships = inspect(Section).relationships

    assert section_relationships["course"].back_populates == "sections"
    assert section_relationships["lessons"].back_populates == "section"


def test_lesson_relationships_are_configured():
    configure_mappers()

    lesson_relationships = inspect(Lesson).relationships

    assert lesson_relationships["section"].back_populates == "lessons"

    assert lesson_relationships["transcript_chunks"].back_populates == "lesson"


def test_transcript_chunk_relationship_is_configured():
    configure_mappers()

    chunk_relationships = inspect(TranscriptChunk).relationships

    assert chunk_relationships["lesson"].back_populates == "transcript_chunks"


def test_embedding_column_has_correct_vector_dimensions():
    embedding_column = TranscriptChunk.__table__.c.embedding

    assert isinstance(embedding_column.type, VECTOR)
    assert embedding_column.type.dim == 1024


def test_transcript_chunk_has_hnsw_cosine_index():
    indexes = TranscriptChunk.__table__.indexes

    hnsw_index = next(
        index
        for index in indexes
        if index.name == "ix_transcript_chunks_embedding_hnsw"
    )

    assert hnsw_index.dialect_options["postgresql"]["using"] == "hnsw"

    assert hnsw_index.dialect_options["postgresql"]["ops"] == {
        "embedding": "vector_cosine_ops"
    }


def test_course_foreign_key_uses_cascade_delete():
    section_foreign_keys = Section.__table__.c.course_id.foreign_keys

    foreign_key = next(iter(section_foreign_keys))

    assert foreign_key.ondelete == "CASCADE"


def test_lesson_position_is_unique_within_section():
    constraints = {constraint.name for constraint in Lesson.__table__.constraints}

    assert "uq_lessons_section_position" in constraints


def test_transcript_chunk_position_is_unique_within_lesson():
    constraints = {
        constraint.name for constraint in TranscriptChunk.__table__.constraints
    }

    assert "uq_transcript_chunks_lesson_index" in constraints
