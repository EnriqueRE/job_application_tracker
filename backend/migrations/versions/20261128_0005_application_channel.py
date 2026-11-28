"""Application Channel: where the candidate applied, from a fixed list.

Existing Applications get a Channel guessed from their free-text vacancy source, checked in
this order (case-insensitive): LinkedIn; the company's own site, including applicant
tracking systems it hosts (Greenhouse, Workable); a job portal (Glassdoor, OCC, a job
board); anything else, blank included, is ``other``.

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-28 21:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHANNELS = ("linkedin", "company_website", "job_portal", "recruiting_firm", "other")

BACKFILL = """
UPDATE applications SET channel = CASE
    WHEN lower(vacancy_source) LIKE '%linkedin%' THEN 'linkedin'
    WHEN lower(vacancy_source) ~ '(sitio|\\msite\\M|greenhouse|workable)' THEN 'company_website'
    WHEN lower(vacancy_source) ~ '(glassdoor|\\mocc\\M|job board)' THEN 'job_portal'
    ELSE 'other'
END
"""


def upgrade() -> None:
    op.add_column(
        "applications",
        sa.Column(
            "channel",
            sa.Enum(*CHANNELS, name="channel", native_enum=False, create_constraint=True),
            nullable=True,
        ),
    )
    op.execute(BACKFILL)
    op.alter_column("applications", "channel", nullable=False)


def downgrade() -> None:
    op.drop_column("applications", "channel")
