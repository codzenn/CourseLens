from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.section import Section
    from app.models.transcript_chunk import TranscriptChunk


class Lesson(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Represents an individual lesson within a course section."""

    __tablename__ = "lessons"

    __table_args__ = (
        UniqueConstraint(
            "section_id",
            "position",
            name="uq_lessons_section_position",
        ),
        CheckConstraint(
            "position >= 0",
            name="ck_lessons_position_non_negative",
        ),
        CheckConstraint(
            "source_format IN ('srt', 'vtt')",
            name="ck_lessons_source_format",
        ),
        CheckConstraint(
            "duration_ms IS NULL OR duration_ms > 0",
            name="ck_lessons_duration_positive",
        ),
    )

    section_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    position: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    original_filename: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
    )

    source_format: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    duration_ms: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    section: Mapped[Section] = relationship(
        "Section",
        back_populates="lessons",
    )

    transcript_chunks: Mapped[list[TranscriptChunk]] = relationship(
        "TranscriptChunk",
        back_populates="lesson",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="TranscriptChunk.chunk_index",
    )
