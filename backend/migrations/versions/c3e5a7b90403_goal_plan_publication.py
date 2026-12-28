"""goal, plan, workout, step, publication outbox, llm calls (epic 3)

Revision ID: c3e5a7b90403
Revises: b2d4f6a80302
Create Date: 2026-12-28 12:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision: str = "c3e5a7b90403"
down_revision: str | Sequence[str] | None = "b2d4f6a80302"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TS = sa.DateTime(timezone=True)


def _athlete() -> sa.Column:
    return sa.Column("athlete_id", sa.Uuid, sa.ForeignKey("athlete.id"), nullable=False)


def upgrade() -> None:
    # The Objectif (FR-4). A target date only until the Épreuve (epic 5).
    op.create_table(
        "goal",
        sa.Column("id", sa.Uuid, primary_key=True),
        _athlete(),
        sa.Column("distance_m", sa.Integer, nullable=False),
        sa.Column("time_s", sa.Integer, nullable=False),
        sa.Column("target_on", sa.Date, nullable=False),
        sa.Column("max_sessions_per_week", sa.Integer, nullable=False),
        sa.Column("secondary", pg.ARRAY(sa.Text), nullable=False),
        sa.Column("created_at", TS, nullable=False),
        sa.CheckConstraint("distance_m > 0 and time_s > 0", name="goal_positive"),
        sa.CheckConstraint(
            "max_sessions_per_week between 1 and 7", name="goal_sessions_per_week"
        ),
    )

    # The Plan and its states (AD-21). One proposed and one active at most.
    op.create_table(
        "plan",
        sa.Column("id", sa.Uuid, primary_key=True),
        _athlete(),
        sa.Column("goal_id", sa.Uuid, sa.ForeignKey("goal.id"), nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("method", sa.Text),
        sa.Column("method_reason", sa.Text),
        sa.Column("rationale", sa.Text),
        sa.Column(
            "pace_threshold_id",
            sa.Uuid,
            sa.ForeignKey("pace_threshold.id"),
            nullable=False,
        ),
        sa.Column(
            "parameter_set_id",
            sa.Uuid,
            sa.ForeignKey("parameter_set.id"),
            nullable=False,
        ),
        sa.Column("goal_pace_low", sa.Integer, nullable=False),
        sa.Column("goal_pace_high", sa.Integer, nullable=False),
        sa.Column("realistic_time_s", sa.Integer),
        sa.Column("hr_zones", pg.ARRAY(sa.Integer), nullable=False),
        sa.Column("instructions", pg.ARRAY(sa.Text), nullable=False),
        sa.Column("job_id", sa.BigInteger),
        sa.Column("step", sa.Text),
        sa.Column("error_code", sa.Text),
        sa.Column("error_message", sa.Text),
        sa.Column("replaces_id", sa.Uuid, sa.ForeignKey("plan.id")),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("proposed_at", TS),
        sa.Column("activated_at", TS),
        sa.Column("ended_at", TS),
        sa.CheckConstraint(
            "status in ('generating', 'failed', 'proposed', 'replaced', 'abandoned',"
            " 'active', 'cancelled', 'finished')",
            name="plan_status",
        ),
    )
    op.create_index(
        "plan_one_proposed",
        "plan",
        ["athlete_id"],
        unique=True,
        postgresql_where=sa.text("status = 'proposed'"),
    )
    op.create_index(
        "plan_one_active",
        "plan",
        ["athlete_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )

    # Séances and their Blocs (AD-8, AD-9). One Séance a day among those not cancelled.
    op.create_table(
        "workout",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("plan_id", sa.Uuid, sa.ForeignKey("plan.id"), nullable=False),
        sa.Column("day", sa.Date, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("intensity_ref", sa.Text, nullable=False),
        sa.Column("volume_amount", sa.Integer, nullable=False),
        sa.Column("volume_unit", sa.Text, nullable=False),
        sa.Column("purpose", sa.Text, nullable=False),
        sa.Column("justification", sa.Text),
        sa.Column("distance_m", sa.Integer, nullable=False),
        sa.Column("duration_s", sa.Integer, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        # resolved_settings_snapshot (AD-8): what the resolution read.
        sa.Column("snapshot", pg.JSONB, nullable=False),
        sa.CheckConstraint(
            "status in ('planned', 'cancelled', 'done', 'missed')",
            name="workout_status",
        ),
        sa.CheckConstraint("volume_unit in ('m', 's')", name="workout_volume_unit"),
    )
    op.create_index(
        "workout_one_per_day",
        "workout",
        ["plan_id", "day"],
        unique=True,
        postgresql_where=sa.text("status <> 'cancelled'"),
    )
    op.create_table(
        "step",
        sa.Column("workout_id", sa.Uuid, sa.ForeignKey("workout.id"), primary_key=True),
        sa.Column("seq", sa.Integer, primary_key=True),
        sa.Column("repeat_group", sa.Integer),  # Blocs of one Repeat share it
        sa.Column("repeat_count", sa.Integer),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("intensity_ref", sa.Text, nullable=False),
        sa.Column("pace_low", sa.Integer),
        sa.Column("pace_high", sa.Integer),
        sa.Column("hr_low", sa.Integer),
        sa.Column("hr_high", sa.Integer),
        sa.Column("hr_first_zone", sa.Integer),
        sa.Column("hr_last_zone", sa.Integer),
        sa.Column("duration_s", sa.Integer),
        sa.Column("distance_m", sa.Integer),
        sa.CheckConstraint(
            "(pace_low is null) <> (hr_low is null)", name="step_one_target"
        ),
        sa.CheckConstraint(
            "(duration_s is null) <> (distance_m is null)", name="step_one_amount"
        ),
    )

    # The only way to write to the calendar (AD-5): a reference, never a copy.
    op.create_table(
        "publication_outbox",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        _athlete(),
        sa.Column("workout_id", sa.Uuid, sa.ForeignKey("workout.id"), nullable=False),
        sa.Column("operation", sa.Text, nullable=False),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("sent_at", TS),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("error_code", sa.Text),
        sa.CheckConstraint(
            "operation in ('upsert', 'delete')", name="publication_operation"
        ),
    )
    op.create_index(
        "publication_pending",
        "publication_outbox",
        ["athlete_id", "id"],
        postgresql_where=sa.text("sent_at is null"),
    )

    # Every call to the LLM, failed ones too (AD-7, NFR4). Never the prompt.
    op.create_table(
        "llm_call",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        _athlete(),
        sa.Column("usage", sa.Text, nullable=False),
        sa.Column("model", sa.Text, nullable=False),
        sa.Column("effort", sa.Text, nullable=False),
        sa.Column("attempt", sa.Integer, nullable=False),
        sa.Column("input_tokens", sa.Integer, nullable=False),
        sa.Column("output_tokens", sa.Integer, nullable=False),
        sa.Column("cost_eur", sa.Numeric(10, 6), nullable=False),
        sa.Column("duration_s", sa.Float, nullable=False),
        sa.Column("outcome", sa.Text, nullable=False),
        sa.Column("job_id", sa.BigInteger),
        sa.Column("created_at", TS, nullable=False),
    )

    # The publication part of sync_status (AD-18).
    op.add_column("sync_status", sa.Column("publication_ok", sa.Boolean))
    op.add_column("sync_status", sa.Column("publication_code", sa.Text))
    op.add_column("sync_status", sa.Column("last_published_at", TS))
    op.add_column("sync_status", sa.Column("last_published_workout", sa.Uuid))
    # A publication state may come before the first sync: no reception state yet.
    op.alter_column("sync_status", "reception_ok", nullable=True)


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
