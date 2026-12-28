"""plan status suspended (story 7.1): the check constraint knows the pause

Revision ID: d7a9c1e26b17
Revises: c5e7a9b14a16
Create Date: 2027-01-04 11:00:00

"""

from collections.abc import Sequence

from alembic import op

revision: str = "d7a9c1e26b17"
down_revision: str | Sequence[str] | None = "c5e7a9b14a16"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("plan_status", "plan", type_="check")
    op.create_check_constraint(
        "plan_status",
        "plan",
        "status in ('generating', 'failed', 'proposed', 'replaced', 'abandoned',"
        " 'active', 'suspended', 'cancelled', 'finished')",
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
