"""goal.race (story 5.1, FR4): an Épreuve or a target date

Revision ID: d0f2b4c70b10
Revises: c9e1a3b60a09
Create Date: 2026-12-29 15:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d0f2b4c70b10"
down_revision: str | Sequence[str] | None = "c9e1a3b60a09"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Every Objectif so far was a target date (epic 3).
    op.add_column(
        "goal",
        sa.Column("race", sa.Boolean, nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
