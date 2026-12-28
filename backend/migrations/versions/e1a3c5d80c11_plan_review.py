"""plan_review (story 5.4, AR28): the Bilan of a Plan, frozen once

Revision ID: e1a3c5d80c11
Revises: d0f2b4c70b10
Create Date: 2026-12-29 18:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "e1a3c5d80c11"
down_revision: str | Sequence[str] | None = "d0f2b4c70b10"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "plan_review",
        sa.Column("plan_id", sa.Uuid, sa.ForeignKey("plan.id"), primary_key=True),
        sa.Column("athlete_id", sa.Uuid, sa.ForeignKey("athlete.id"), nullable=False),
        sa.Column("body", JSONB, nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
