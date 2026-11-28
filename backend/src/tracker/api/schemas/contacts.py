"""Request and response models for Contacts and Involvements."""

from datetime import datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from tracker.api.schemas.applications import ApplicationOrganization, HttpUrlString
from tracker.domain import ApplicationStatus, InvolvementKind


def _email(value: str) -> str:
    local, at, domain = value.partition("@")
    if not at or not local or "." not in domain or " " in value:
        raise ValueError("must be an email address like name@example.com")
    return value


ContactName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]
Email = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=320), AfterValidator(_email)
]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, max_length=64)]


class ContactCreate(BaseModel):
    name: ContactName
    title: Title | None = None
    organization_id: int | None = None
    """Where they work now; need not be the Organization of their Applications."""
    email: Email | None = None
    phone: Phone | None = None
    linkedin_url: HttpUrlString | None = None
    notes: str | None = None


class ContactUpdate(BaseModel):
    """Partial update: only the fields sent change. The name can't be null."""

    model_config = ConfigDict(extra="forbid")

    name: ContactName | None = None
    title: Title | None = None
    organization_id: int | None = None
    email: Email | None = None
    phone: Phone | None = None
    linkedin_url: HttpUrlString | None = None
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def _name_not_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("may not be null")
        return value


class ContactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    title: str | None
    organization: ApplicationOrganization | None
    """Where they work now."""
    email: str | None
    phone: str | None
    linkedin_url: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class InvolvementApplication(BaseModel):
    """The Application an Involvement is on, as shown on a Contact."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    organization: ApplicationOrganization
    current_status: ApplicationStatus
    archived_at: datetime | None


class ContactInvolvementRead(BaseModel):
    """One of a Contact's Involvements, with the Application it is on."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: InvolvementKind
    application: InvolvementApplication


class ContactDetail(ContactRead):
    """A Contact with their Involvements across Applications, oldest first."""

    involvements: list[ContactInvolvementRead]


class InvolvementRead(BaseModel):
    """One Involvement on an Application, with the Contact."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: InvolvementKind
    contact: ContactRead


class InvolvementCreate(BaseModel):
    """Involve a Contact in the Application in one or more ways, all or none."""

    contact_id: int
    kinds: list[InvolvementKind] = Field(min_length=1)
