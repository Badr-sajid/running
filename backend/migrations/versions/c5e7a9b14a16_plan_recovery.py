"""plan recovery marks (story 7.6, AD-28): the Mode Reprise frozen on the Plan

Revision ID: c5e7a9b14a16
Revises: b4d6f8a03f15
Create Date: 2027-01-04 10:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c5e7a9b14a16"
down_revision: str | Sequence[str] | None = "b4d6f8a03f15"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("plan", sa.Column("recovery_started_on", sa.Date))
    op.add_column("plan", sa.Column("last_run_before_break_on", sa.Date))
    op.add_column("plan", sa.Column("last_normal_week_start", sa.Date))
    op.add_column("plan", sa.Column("last_normal_week_volume_m", sa.Integer))
    op.add_column("plan", sa.Column("last_normal_week_longest_m", sa.Integer))


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
