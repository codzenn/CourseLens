from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID as PythonUUID

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.section import Section


class Course(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Represents an uploaded educational course."""

    __tablename__ = "courses"

    owner_id: Mapped[PythonUUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_courses_owner_id_users",
            ondelete="RESTRICT",
        ),
        nullable=True,
        index=True,
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    sections: Mapped[list[Section]] = relationship(
        "Section",
        back_populates="course",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Section.position",
    )
