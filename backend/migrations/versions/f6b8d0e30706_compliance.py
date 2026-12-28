"""compliance (story 4.4, AD-22)

Revision ID: f6b8d0e30706
Revises: e5a7c9d20605
Create Date: 2026-12-28 22:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision: str = "f6b8d0e30706"
down_revision: str | Sequence[str] | None = "e5a7c9d20605"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # One Conformité per run (unique), computed when its attachment is confirmed and
    # again only if a longer run takes the Séance before the Ressenti (AD-22).
    op.create_table(
        "compliance",
        sa.Column("athlete_id", sa.Uuid, primary_key=True),
        sa.Column("icu_activity_id", sa.Text, primary_key=True),
        sa.Column("workout_id", sa.Uuid, sa.ForeignKey("workout.id")),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("code", sa.Text),
        sa.Column("score_pct", sa.Integer),
        sa.Column("respected", sa.Boolean),
        sa.Column("raw_pace", sa.Boolean, nullable=False),
        sa.Column("steps", pg.JSONB, nullable=False),
        sa.Column(
            "parameter_set_id",
            sa.Uuid,
            sa.ForeignKey("parameter_set.id"),
            nullable=False,
        ),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["athlete_id", "icu_activity_id"],
            ["run_attachment.athlete_id", "run_attachment.icu_activity_id"],
        ),
        sa.CheckConstraint(
            "status in ('evaluated', 'not_evaluable')", name="compliance_status"
        ),
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
