"""overload_episode (story 8.2, AD-29): what the detector saw, open or ended

Revision ID: e8b0d2f37c18
Revises: d7a9c1e26b17
Create Date: 2027-01-05 10:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "e8b0d2f37c18"
down_revision: str | Sequence[str] | None = "d7a9c1e26b17"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "overload_episode",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("athlete_id", sa.Uuid, sa.ForeignKey("athlete.id"), nullable=False),
        sa.Column("triggered_on", sa.Date, nullable=False),
        sa.Column("ended_on", sa.Date),
        sa.Column("hard_runs", JSONB, nullable=False),
        sa.Column("measured", JSONB, nullable=False),
        sa.Column("proposal_id", sa.Uuid, sa.ForeignKey("proposal.id")),
        sa.Column(
            "parameter_set_id",
            sa.Uuid,
            sa.ForeignKey("parameter_set.id"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    # At most one open episode per athlete (AD-29).
    op.create_index(
        "overload_episode_one_open",
        "overload_episode",
        ["athlete_id"],
        unique=True,
        postgresql_where=sa.text("ended_on is null"),
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
