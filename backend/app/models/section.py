from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import (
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
    from app.models.course import Course
    from app.models.lesson import Lesson


class Section(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Represents a course section."""

    __tablename__ = "sections"

    __table_args__ = (
        UniqueConstraint(
            "course_id",
            "position",
            name="uq_sections_course_position",
        ),
        CheckConstraint(
            "position >= 0",
            name="ck_sections_position_non_negative",
        ),
    )

    course_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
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

    course: Mapped[Course] = relationship(
        "Course",
        back_populates="sections",
    )

    lessons: Mapped[list[Lesson]] = relationship(
        "Lesson",
        back_populates="section",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Lesson.position",
    )
