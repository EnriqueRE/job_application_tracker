"""Next Action description: a Next Action is a date plus what to do.

Next Actions imported from JobTrack have only a date; they get the description
``Follow up``, which is what those dates meant there.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-28 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "applications", sa.Column("next_action_description", sa.String(length=255), nullable=True)
    )
    op.execute(
        "UPDATE applications SET next_action_description = 'Follow up' "
        "WHERE next_action_at IS NOT NULL"
    )
    op.create_check_constraint(
        op.f("ck_applications_next_action_complete"),
        "applications",
        "(next_action_at IS NULL) = (next_action_description IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_applications_next_action_complete"), "applications", type_="check")
    op.drop_column("applications", "next_action_description")
