"""Add OIDC users and enforce new owner references.

Revision ID: 82f37c17d2ab
Revises: c6e71e2a495d
Create Date: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "82f37c17d2ab"
down_revision: str | Sequence[str] | None = "c6e71e2a495d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("issuer", sa.String(length=512), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("issuer", "subject", name="uq_users_issuer_subject"),
    )
    op.create_table(
        "api_rate_limit_counters",
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scope", sa.String(length=32), nullable=False),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False),
        sa.CheckConstraint("request_count >= 0", name="ck_api_rate_request_count"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("owner_id", "scope"),
    )
    op.create_index(
        "ix_ingestion_jobs_status_created_at",
        "ingestion_jobs",
        ["status", "created_at"],
    )

    # Previous single-owner data may refer to a configured UUID without a
    # matching identity-provider record. NOT VALID protects new writes while
    # preserving existing rows until an operator performs a verified backfill.
    op.execute(
        """
        ALTER TABLE courses
        ADD CONSTRAINT fk_courses_owner_id_users
        FOREIGN KEY (owner_id) REFERENCES users (id)
        ON DELETE RESTRICT NOT VALID
        """
    )
    op.execute(
        """
        ALTER TABLE conversations
        ADD CONSTRAINT fk_conversations_owner_id_users
        FOREIGN KEY (owner_id) REFERENCES users (id)
        ON DELETE RESTRICT NOT VALID
        """
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ingestion_jobs_status_created_at",
        table_name="ingestion_jobs",
    )
    op.drop_constraint(
        "fk_conversations_owner_id_users",
        "conversations",
        type_="foreignkey",
    )
    op.drop_constraint("fk_courses_owner_id_users", "courses", type_="foreignkey")
    op.drop_table("api_rate_limit_counters")
    op.drop_table("users")
