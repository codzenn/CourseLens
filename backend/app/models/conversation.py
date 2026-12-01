from __future__ import annotations

from uuid import UUID as PythonUUID

from sqlalchemy import ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Conversation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Course-scoped conversation owned by one API principal."""

    __tablename__ = "conversations"
    __table_args__ = (Index("ix_conversations_owner_course", "owner_id", "course_id"),)

    owner_id: Mapped[PythonUUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_conversations_owner_id_users",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    course_id: Mapped[PythonUUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
    )
