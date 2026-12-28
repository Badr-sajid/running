"""chore_run (story 4.14, AR41): the nightly backups and the weekly lake maintenance

Revision ID: c9e1a3b60a09
Revises: b8d0f2a50908
Create Date: 2026-12-29 12:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c9e1a3b60a09"
down_revision: str | Sequence[str] | None = "b8d0f2a50908"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Not the athlete's data: kept when the trial is erased, never read by dbt.
    op.create_table(
        "chore_run",
        sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
        sa.Column("chore", sa.Text, nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ok", sa.Boolean, nullable=False),
        sa.Column("cause", sa.Text),
        sa.CheckConstraint(
            "chore in ('backup', 'maintenance')", name="chore_run_chore"
        ),
        sa.CheckConstraint("ok = (cause is null)", name="chore_run_cause"),
    )
    op.create_index("chore_run_latest", "chore_run", ["chore", "finished_at"])


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
