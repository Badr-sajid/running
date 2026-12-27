"""import, profile, threshold, jobs (epic 2)

Revision ID: b2d4f6a80302
Revises: a1c3e5f70201
Create Date: 2026-12-27 21:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from procrastinate.schema import SchemaManager
from sqlalchemy.dialects import postgresql as pg

revision: str = "b2d4f6a80302"
down_revision: str | Sequence[str] | None = "a1c3e5f70201"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TS = sa.DateTime(timezone=True)


def _athlete() -> sa.Column:
    return sa.Column("athlete_id", sa.Uuid, sa.ForeignKey("athlete.id"), nullable=False)


def upgrade() -> None:
    # Procrastinate's own tables (AD-6), at the version pinned in uv.lock. A later
    # Procrastinate upgrade brings its SQL migrations: apply them in a new revision.
    # Straight to psycopg, without parameters: the schema has colons and percent signs
    # that SQLAlchemy and psycopg would read as placeholders. Same transaction.
    with op.get_bind().connection.dbapi_connection.cursor() as cursor:
        cursor.execute(SchemaManager.get_schema())

    # Adjustable values, versioned and immutable, per athlete (AD-11).
    op.create_table(
        "parameter_set",
        sa.Column("id", sa.Uuid, primary_key=True),
        _athlete(),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("values", pg.JSONB, nullable=False),
        sa.Column("created_at", TS, nullable=False),
        sa.UniqueConstraint("athlete_id", "version"),
    )

    # The initial import and its batches, fixed when it starts (AD-2).
    op.create_table(
        "history_import",
        sa.Column("id", sa.Uuid, primary_key=True),
        _athlete(),
        sa.Column("started_at", TS, nullable=False),
        sa.Column("first_activity_on", sa.Date),
        sa.Column(
            "parameter_set_id",
            sa.Uuid,
            sa.ForeignKey("parameter_set.id"),
            nullable=False,
        ),
        sa.UniqueConstraint("athlete_id"),
    )
    op.create_table(
        "history_batch",
        sa.Column(
            "import_id", sa.Uuid, sa.ForeignKey("history_import.id"), primary_key=True
        ),
        sa.Column("seq", sa.Integer, primary_key=True),
        sa.Column("oldest", sa.Date, nullable=False),
        sa.Column("newest", sa.Date, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("error_code", sa.Text),
        sa.Column("updated_at", TS, nullable=False),
        sa.CheckConstraint(
            "status in ('pending', 'running', 'done', 'failed')",
            name="history_batch_status",
        ),
    )

    # Pace threshold versions, immutable (AD-27).
    op.create_table(
        "pace_threshold",
        sa.Column("id", sa.Uuid, primary_key=True),
        _athlete(),
        sa.Column("s_per_km", sa.Integer, nullable=False),
        sa.Column("origin", sa.Text, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("estimated_on", sa.Date, nullable=False),
        sa.Column("effective_from", sa.Date),
        sa.Column("confirmed_at", TS),
        sa.Column(
            "parameter_set_id",
            sa.Uuid,
            sa.ForeignKey("parameter_set.id"),
            nullable=False,
        ),
        sa.Column("created_at", TS, nullable=False),
        sa.CheckConstraint(
            "origin in ('initial', 'manual', 'best_effort', 'periodic', 'recovery')",
            name="pace_threshold_origin",
        ),
        sa.CheckConstraint(
            "status in ('estimated', 'confirmed', 'rejected')",
            name="pace_threshold_status",
        ),
        sa.CheckConstraint(
            "(status = 'confirmed') = (effective_from is not null"
            " and confirmed_at is not null)",
            name="pace_threshold_confirmed_dates",
        ),
    )

    # The runner profile (FR-2, FR-3), with its empty nutrition slot.
    op.create_table(
        "runner_profile",
        sa.Column("athlete_id", sa.Uuid, sa.ForeignKey("athlete.id"), primary_key=True),
        sa.Column("injuries_current", sa.Text, nullable=False),
        sa.Column("injuries_past", sa.Text, nullable=False),
        sa.Column("available_days", pg.ARRAY(sa.Text), nullable=False),
        sa.Column("long_run_day", sa.Text, nullable=False),
        sa.Column("timezone", sa.Text, nullable=False),
        sa.Column("nutrition", pg.JSONB),
        sa.Column("validated_at", TS, nullable=False),
        sa.Column("updated_at", TS, nullable=False),
    )
    op.create_table(
        "unavailability",
        sa.Column("id", sa.Uuid, primary_key=True),
        _athlete(),
        sa.Column("start_on", sa.Date, nullable=False),
        sa.Column("end_on", sa.Date, nullable=False),
        sa.Column("note", sa.Text, nullable=False),
        sa.CheckConstraint("end_on >= start_on", name="unavailability_dates"),
    )

    # Reception of runs, one of the three parts of sync_status (AD-18).
    op.create_table(
        "sync_status",
        sa.Column("athlete_id", sa.Uuid, sa.ForeignKey("athlete.id"), primary_key=True),
        sa.Column("reception_ok", sa.Boolean, nullable=False),
        sa.Column("reception_code", sa.Text),
        sa.Column("last_sync_at", TS),
        sa.Column("updated_at", TS, nullable=False),
    )

    # Monotonic steps of long jobs, read by GET /jobs/{job_id} (AD-6).
    op.create_table(
        "job_progress",
        sa.Column("job_id", sa.BigInteger, primary_key=True),
        _athlete(),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("steps_done", sa.Integer, nullable=False),
        sa.Column("steps_total", sa.Integer, nullable=False),
        sa.Column("step", sa.Text),
        sa.Column("error_code", sa.Text),
        sa.Column("updated_at", TS, nullable=False),
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
