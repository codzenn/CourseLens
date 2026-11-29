from __future__ import annotations

from typing import TYPE_CHECKING

from pgvector.sqlalchemy import VECTOR
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import EMBEDDING_DIMENSION
from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.lesson import Lesson


class TranscriptChunk(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Represents an embedded, timestamped transcript chunk."""

    __tablename__ = "transcript_chunks"

    __table_args__ = (
        UniqueConstraint(
            "lesson_id",
            "chunk_index",
            name="uq_transcript_chunks_lesson_index",
        ),
        CheckConstraint(
            "chunk_index >= 0",
            name="ck_transcript_chunks_index_non_negative",
        ),
        CheckConstraint(
            "start_ms >= 0",
            name="ck_transcript_chunks_start_non_negative",
        ),
        CheckConstraint(
            "end_ms > start_ms",
            name="ck_transcript_chunks_valid_timestamp_range",
        ),
        CheckConstraint(
            "token_count > 0",
            name="ck_transcript_chunks_token_count_positive",
        ),
        Index(
            "ix_transcript_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={
                "m": 16,
                "ef_construction": 64,
            },
            postgresql_ops={
                "embedding": "vector_cosine_ops",
            },
        ),
        Index(
            "ix_transcript_chunks_content_fts_gin",
            text("to_tsvector('english', content)"),
            postgresql_using="gin",
        ),
    )

    lesson_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("lessons.id", ondelete="CASCADE"),
        nullable=False,
    )

    chunk_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    start_ms: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    end_ms: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    token_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    source_cue_sequences: Mapped[list[int]] = mapped_column(
        JSONB,
        nullable=False,
    )

    chunk_metadata: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    embedding: Mapped[list[float]] = mapped_column(
        VECTOR(EMBEDDING_DIMENSION),
        nullable=False,
    )

    lesson: Mapped[Lesson] = relationship(
        "Lesson",
        back_populates="transcript_chunks",
    )
