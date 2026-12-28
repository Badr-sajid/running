"""run_note (story 4.19, AD-7): « Mes notes », carried by the run, never in a prompt

Revision ID: b8d0f2a50908
Revises: a7c9e1f40807
Create Date: 2026-12-29 09:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b8d0f2a50908"
down_revision: str | Sequence[str] | None = "a7c9e1f40807"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Excluded from dbt and from every LLM prompt (AD-7): only the run screen reads it.
    op.create_table(
        "run_note",
        sa.Column("athlete_id", sa.Uuid, primary_key=True),
        sa.Column("icu_activity_id", sa.Text, primary_key=True),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["athlete_id", "icu_activity_id"],
            ["run_attachment.athlete_id", "run_attachment.icu_activity_id"],
        ),
        sa.CheckConstraint("length(text) <= 2000", name="run_note_length"),
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only migrations")
