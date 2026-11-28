"""Schemas for an Application's timeline (Application Events) and its Status Override."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from tracker.api.schemas.applications import NextActionDescription
from tracker.domain import ApplicationEventType, ApplicationStatus, NextActionChoice


class ApplicationStatusRead(BaseModel):
    """An Application's Pipeline Status after a timeline or Status Override change."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    current_status: ApplicationStatus
    status_overridden: bool


class ApplicationEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int
    event_type: ApplicationEventType
    occurred_at: datetime | None
    notes: str | None
    resulting_status: ApplicationStatus | None
    created_at: datetime


class NextActionChange(BaseModel):
    """What logging an Application Event does to the Next Action. ``at`` and ``description``
    are required for ``replace`` and refused otherwise."""

    choice: NextActionChoice = NextActionChoice.KEEP
    at: date | None = None
    description: NextActionDescription | None = None


class ApplicationEventCreate(BaseModel):
    """A new Application Event. ``resulting_status`` defaults to the status the
    event type implies (none for ``contacted``, ``follow_up`` and ``note``).

    ``next_action`` is applied in the same transaction; omitted, the Next Action is kept.
    """

    event_type: ApplicationEventType
    occurred_at: datetime | None = None
    notes: str | None = None
    resulting_status: ApplicationStatus | None = None
    next_action: NextActionChange = Field(default_factory=NextActionChange)


class ApplicationEventTypeRead(BaseModel):
    """One Application Event type: the Pipeline Status it sets (if any) and the Next Action
    choice logging it starts on."""

    event_type: ApplicationEventType
    resulting_status: ApplicationStatus | None
    next_action_default: NextActionChoice


class ApplicationEventUpdate(BaseModel):
    """Fields to change on an Application Event; omitted fields stay as they are.

    Changing ``event_type`` without a ``resulting_status`` re-derives the resulting
    status from the new type.
    """

    event_type: ApplicationEventType | None = None
    occurred_at: datetime | None = None
    notes: str | None = None
    resulting_status: ApplicationStatus | None = None

    @field_validator("event_type")
    @classmethod
    def _event_type_not_null(cls, value: ApplicationEventType | None) -> ApplicationEventType:
        if value is None:
            raise ValueError("event_type cannot be null; omit it to keep the current type")
        return value


class StatusOverrideSet(BaseModel):
    """The Pipeline Status to pin by hand."""

    status: ApplicationStatus


class ApplicationEventMutation(BaseModel):
    """The event that was added or edited, plus the Application's updated Pipeline Status."""

    event: ApplicationEventRead
    application: ApplicationStatusRead
