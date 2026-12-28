"""feedback (story 4.7, AD-7, AD-23)

Revision ID: a7c9e1f40807
Revises: f6b8d0e30706
Create Date: 2026-12-28 23:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a7c9e1f40807"
down_revision: str | Sequence[str] | None = "f6b8d0e30706"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # One Feedback per run, created with its Ressenti; the texts only once checked.
    op.create_table(
        "feedback",
        sa.Column("athlete_id", sa.Uuid, primary_key=True),
        sa.Column("icu_activity_id", sa.Text, primary_key=True),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("strength", sa.Text),
        sa.Column("improvement", sa.Text),
        sa.Column("consequence", sa.Text),
        sa.Column("failure_cause", sa.Text),
        sa.Column("relaunch_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("job_id", sa.BigInteger),
        sa.Column("parameter_set_id", sa.Uuid, sa.ForeignKey("parameter_set.id")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["athlete_id", "icu_activity_id"],
            ["run_attachment.athlete_id", "run_attachment.icu_activity_id"],
        ),
        sa.CheckConstraint(
            "status in ('generating', 'ready', 'failed', 'stopped')",
            name="feedback_status",
        ),
        sa.CheckConstraint(
            "(status = 'ready') = (strength IS NOT NULL)",
            name="feedback_text_when_ready",
        ),
        sa.CheckConstraint(
            "relaunch_count between 0 and 2", name="feedback_relaunches"
        ),
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
