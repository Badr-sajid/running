"""feeling (story 4.2, AD-23)

Revision ID: e5a7c9d20605
Revises: d4f6b8c10504
Create Date: 2026-12-28 20:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e5a7c9d20605"
down_revision: str | Sequence[str] | None = "d4f6b8c10504"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Insert only, one row per run (AD-23): the key makes a double send harmless.
    op.create_table(
        "feeling",
        sa.Column("athlete_id", sa.Uuid, primary_key=True),
        sa.Column("icu_activity_id", sa.Text, primary_key=True),
        sa.Column("value", sa.Text, nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["athlete_id", "icu_activity_id"],
            ["run_attachment.athlete_id", "run_attachment.icu_activity_id"],
        ),
        sa.CheckConstraint("value in ('easy', 'normal', 'hard')", name="feeling_value"),
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
