"""Add an English full-text search index for transcript chunks.

Revision ID: b34a2cde761f
Revises: a5b11a6cefed
Create Date: 2026-11-30 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b34a2cde761f"
down_revision: str | Sequence[str] | None = "a5b11a6cefed"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_transcript_chunks_content_fts_gin",
        "transcript_chunks",
        [sa.text("to_tsvector('english', content)")],
        postgresql_using="gin",
    )


def downgrade() -> None:
    op.drop_index(
        "ix_transcript_chunks_content_fts_gin",
        table_name="transcript_chunks",
    )
