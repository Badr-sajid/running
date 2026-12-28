"""proposal (epic 6, AD-4): an intention to confirm, refuse or put off

Revision ID: f2b4d6e90d12
Revises: e1a3c5d80c11
Create Date: 2026-12-30 10:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "f2b4d6e90d12"
down_revision: str | Sequence[str] | None = "e1a3c5d80c11"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "proposal",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("athlete_id", sa.Uuid, sa.ForeignKey("athlete.id"), nullable=False),
        sa.Column("plan_id", sa.Uuid, sa.ForeignKey("plan.id")),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("payload", JSONB, nullable=False),
        sa.Column("proposed_on", sa.Date, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("base_plan_version", sa.Integer),
        sa.Column("dismissed_at", sa.DateTime(timezone=True)),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
    )
    # At most one open proposal of each kind per athlete (AD-21).
    op.create_index(
        "proposal_one_open_per_kind",
        "proposal",
        ["athlete_id", "kind"],
        unique=True,
        postgresql_where=sa.text("status = 'open'"),
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
