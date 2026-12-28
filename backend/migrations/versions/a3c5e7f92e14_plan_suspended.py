"""plan suspended (story 7.1, AD-21): at most one Plan active or suspended

Revision ID: a3c5e7f92e14
Revises: f2b4d6e90d12
Create Date: 2027-01-02 10:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a3c5e7f92e14"
down_revision: str | Sequence[str] | None = "f2b4d6e90d12"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index("plan_one_active", table_name="plan")
    op.create_index(
        "plan_one_active",
        "plan",
        ["athlete_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('active', 'suspended')"),
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
