"""run attachment (story 4.1, AD-22)

Revision ID: d4f6b8c10504
Revises: c3e5a7b90403
Create Date: 2026-12-28 18:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4f6b8c10504"
down_revision: str | Sequence[str] | None = "c3e5a7b90403"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    # One row per eligible run, planned or not (AD-22); written by attach_run only.
    op.create_table(
        "run_attachment",
        sa.Column("athlete_id", sa.Uuid, sa.ForeignKey("athlete.id"), primary_key=True),
        sa.Column("icu_activity_id", sa.Text, primary_key=True),
        # Local wall time of the run (AR18): its date is the local day.
        sa.Column("started_at", sa.DateTime(timezone=False), nullable=False),
        sa.Column("day", sa.Date, nullable=False),
        sa.Column("distance_m", sa.Integer, nullable=False),
        sa.Column("workout_id", sa.Uuid, sa.ForeignKey("workout.id")),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("reason", sa.Text),
        sa.Column("decided_at", TS, nullable=False),
        sa.CheckConstraint(
            "status in ('proposed', 'confirmed', 'rejected', 'unplanned')",
            name="run_attachment_status",
        ),
        sa.CheckConstraint(
            "(status = 'unplanned') = (workout_id is null)",
            name="run_attachment_workout",
        ),
    )
    # A Séance has at most one run holding it.
    op.create_index(
        "run_attachment_one_holder",
        "run_attachment",
        ["workout_id"],
        unique=True,
        postgresql_where=sa.text("status in ('proposed', 'confirmed')"),
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
