"""Add audited, expiring publication exceptions for revisions."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0031_publication_exceptions"
down_revision: str | None = "0030_canonization_authority"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Persist reviewer, reason, expiry, and one-time use for each exception."""
    op.create_table(
        "publication_exceptions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("revision_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("approver_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.ForeignKeyConstraint(
            ["approver_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["revision_id"], ["publication_revisions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        comment="Audited exceptions to the active-source publication gate",
    )
    op.create_index(
        "ix_publication_exceptions_open_revision",
        "publication_exceptions",
        ["revision_id", "expires_at"],
        postgresql_where=sa.text("consumed_at IS NULL AND deleted_at IS NULL"),
    )


def downgrade() -> None:
    """Remove revision publication exceptions."""
    op.drop_index(
        "ix_publication_exceptions_open_revision",
        table_name="publication_exceptions",
    )
    op.drop_table("publication_exceptions")
