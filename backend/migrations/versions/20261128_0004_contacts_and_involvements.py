"""Contacts and Involvements; an Organization is never a recruiter (a person is a Contact).

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-28 20:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TYPE_CONSTRAINT = "ck_organizations_organization_type"


def _organization_types(*values: str) -> str:
    listed = ", ".join(f"'{value}'" for value in values)
    return f"organization_type IN ({listed})"


def upgrade() -> None:
    recruiters = op.get_bind().scalar(
        sa.text("SELECT count(*) FROM organizations WHERE organization_type = 'recruiter'")
    )
    if recruiters:
        raise RuntimeError(
            f"{recruiters} Organizations have type 'recruiter'; recreate them as Contacts "
            "or change their type before upgrading"
        )
    op.drop_constraint(op.f(TYPE_CONSTRAINT), "organizations", type_="check")
    op.create_check_constraint(
        op.f(TYPE_CONSTRAINT),
        "organizations",
        _organization_types("company", "recruiting_firm", "portal"),
    )

    op.create_table(
        "contacts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("organization_id", sa.Integer(), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("phone", sa.String(length=64), nullable=True),
        sa.Column("linkedin_url", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_contacts_organization_id_organizations"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contacts")),
    )
    op.create_index("ix_contacts_organization_id", "contacts", ["organization_id"])

    op.create_table(
        "involvements",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("contact_id", sa.Integer(), nullable=False),
        sa.Column("application_id", sa.Integer(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "recruiter",
                "hiring_manager",
                "interviewer",
                "referral",
                "outreach",
                "other",
                name="involvement_kind",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["applications.id"],
            name=op.f("fk_involvements_application_id_applications"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["contact_id"],
            ["contacts.id"],
            name=op.f("fk_involvements_contact_id_contacts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_involvements")),
        sa.UniqueConstraint(
            "contact_id", "application_id", "kind", name="contact_application_kind"
        ),
    )
    op.create_index("ix_involvements_application_id", "involvements", ["application_id"])


def downgrade() -> None:
    op.drop_index("ix_involvements_application_id", table_name="involvements")
    op.drop_table("involvements")
    op.drop_index("ix_contacts_organization_id", table_name="contacts")
    op.drop_table("contacts")
    op.drop_constraint(op.f(TYPE_CONSTRAINT), "organizations", type_="check")
    op.create_check_constraint(
        op.f(TYPE_CONSTRAINT),
        "organizations",
        _organization_types("company", "recruiter", "recruiting_firm", "portal"),
    )
