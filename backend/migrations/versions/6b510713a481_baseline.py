"""baseline

Revision ID: 6b510713a481
Revises:
Create Date: 2026-12-19 00:00:46.586904

"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "6b510713a481"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Starting point of the schema: it only creates Alembic's version table.
    pass


def downgrade() -> None:
    # Migrations only go forward: the pg_dump taken before each
    # deployment is the way back.
    raise NotImplementedError("forward-only migrations")
