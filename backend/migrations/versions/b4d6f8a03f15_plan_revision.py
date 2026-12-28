"""plan revision (stories 7.3, 7.4): a new version of the current Plan's rest

Revision ID: b4d6f8a03f15
Revises: a3c5e7f92e14
Create Date: 2027-01-03 10:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b4d6f8a03f15"
down_revision: str | Sequence[str] | None = "a3c5e7f92e14"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("plan", sa.Column("revises_id", sa.Uuid, sa.ForeignKey("plan.id")))
    op.add_column("plan", sa.Column("revises_digest", sa.Text))


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
