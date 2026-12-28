"""calibration_episode (story 8.3, AD-29): periods of illness or fatigue dated by Badr

They are health data: in the app database, saved with it, never in the repository
(AR30).

Revision ID: f9c1e3a48d19
Revises: e8b0d2f37c18
Create Date: 2027-01-05 14:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f9c1e3a48d19"
down_revision: str | Sequence[str] | None = "e8b0d2f37c18"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "calibration_episode",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("athlete_id", sa.Uuid, sa.ForeignKey("athlete.id"), nullable=False),
        sa.Column("starts_on", sa.Date, nullable=False),
        sa.Column("ends_on", sa.Date, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("ends_on >= starts_on", name="calibration_episode_order"),
        sa.CheckConstraint(
            "kind in ('sick', 'fatigue')", name="calibration_episode_kind"
        ),
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
