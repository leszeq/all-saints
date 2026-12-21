"""Index both lookup directions for person catalogue facet relations."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0033_facet_relation_indexes"
down_revision: str | None = "0032_transactional_outbox"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Index reverse lookups; the composite PKs already cover person_id first."""
    op.create_index(
        "ix_person_occupations_occupation_id",
        "person_occupations",
        ["occupation_id"],
    )
    op.create_index(
        "ix_person_orders_order_id",
        "person_orders",
        ["order_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_person_orders_order_id", table_name="person_orders")
    op.drop_index("ix_person_occupations_occupation_id", table_name="person_occupations")
