"""Application use cases: CRUD, search, archive/restore, Application Events and the
Pipeline Status they derive, and the Status Override."""

from collections.abc import Collection
from datetime import date, datetime, timedelta
from enum import StrEnum
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tracker.domain import (
    Application,
    ApplicationEvent,
    ApplicationEventType,
    ApplicationStatus,
    Channel,
    NextActionChoice,
    Organization,
    status_for_event,
)
from tracker.domain.models import utc_now
from tracker.services.errors import InvalidValueError, NotFoundError, OrganizationArchivedError

UPDATABLE_FIELDS = frozenset(
    {
        "organization_id",
        "role",
        "location",
        "work_arrangement",
        "vacancy_source",
        "channel",
        "vacancy_url",
        "vacancy_age",
        "applied_at",
        "next_action_at",
        "next_action_description",
        "job_description",
        "interview_notes",
        "application_notes",
    }
)
"""Fields ``create``/``update`` accept. The Pipeline Status is not among them: it changes only
through Application Events or the Status Override."""

EVENT_UPDATABLE_FIELDS = frozenset({"event_type", "occurred_at", "notes", "resulting_status"})


DUE_SOON_DAYS = 7
"""An Application is Due Soon when its Next Action is Overdue or due within this many days."""


class ApplicationSort(StrEnum):
    """Date columns an Application list can be sorted by."""

    APPLIED_AT = "applied_at"
    NEXT_ACTION_AT = "next_action_at"
    UPDATED_AT = "updated_at"


class SortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"


def _reject_unknown(fields: dict[str, Any]) -> None:
    unknown = fields.keys() - UPDATABLE_FIELDS
    if unknown:
        raise InvalidValueError(f"Application has no settable fields {sorted(unknown)}")


def _require_complete_next_action(at: date | None, description: str | None) -> None:
    """A Next Action has both a date and a description, or the Application has none."""
    if (at is None) != (description is None):
        missing = "description" if description is None else "date"
        raise InvalidValueError(
            f"A Next Action needs both a date and a description; the {missing} is missing"
        )


class ApplicationService:
    """Operations on Applications and their Application Events.

    Methods flush; the caller owns the transaction.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    # Applications

    def create(
        self, *, organization_id: int, role: str, channel: Channel, **fields: Any
    ) -> Application:
        """Create an Application in ``saved``; ``fields`` are optional ``UPDATABLE_FIELDS``."""
        _reject_unknown(fields)
        _require_complete_next_action(
            fields.get("next_action_at"), fields.get("next_action_description")
        )
        self._require_organization(organization_id)
        application = Application(
            organization_id=organization_id, role=role, channel=channel, **fields
        )
        self.session.add(application)
        self.session.flush()
        return application

    def get(self, application_id: int) -> Application:
        application = self.session.get(Application, application_id)
        if application is None:
            raise NotFoundError(f"Application {application_id} was not found")
        return application

    def search(
        self,
        *,
        organization_name: str | None = None,
        role: str | None = None,
        statuses: Collection[ApplicationStatus] = (),
        channels: Collection[Channel] = (),
        include_archived: bool = False,
        sort: ApplicationSort = ApplicationSort.APPLIED_AT,
        order: SortOrder = SortOrder.DESC,
    ) -> list[Application]:
        """Filter Applications. ``organization_name`` and ``role`` are case-insensitive
        substrings; ``statuses`` keeps Applications in any of the given Pipeline Statuses and
        ``channels`` those with any of the given Channels.

        Ordered by the ``sort`` date in ``order`` (Applications without that date last either
        way), then newest id. Default: most recently applied first.
        """
        statement = select(Application).join(Application.organization)
        if organization_name and organization_name.strip():
            statement = statement.where(Organization.name.ilike(f"%{organization_name.strip()}%"))
        if role and role.strip():
            statement = statement.where(Application.role.ilike(f"%{role.strip()}%"))
        if statuses:
            statement = statement.where(Application.current_status.in_(statuses))
        if channels:
            statement = statement.where(Application.channel.in_(channels))
        if not include_archived:
            statement = statement.where(Application.archived_at.is_(None))
        column = getattr(Application, sort.value)
        direction = column.asc() if order is SortOrder.ASC else column.desc()
        statement = statement.order_by(direction.nulls_last(), Application.id.desc())
        return list(self.session.scalars(statement))

    def status_counts(self) -> dict[ApplicationStatus, int]:
        """How many non-archived Applications are in each Pipeline Status (every status
        present, in pipeline order, zero when empty)."""
        rows = self.session.execute(
            select(Application.current_status, func.count())
            .where(Application.archived_at.is_(None))
            .group_by(Application.current_status)
        )
        counts: dict[ApplicationStatus, int] = dict.fromkeys(ApplicationStatus, 0)
        for status, count in rows:
            counts[status] = count
        return counts

    def due(self, today: date, *, within_days: int = DUE_SOON_DAYS) -> list[Application]:
        """Active Applications whose Next Action is Overdue or due at most ``within_days``
        after ``today``, soonest first (then oldest id)."""
        statement = (
            select(Application)
            .where(
                Application.archived_at.is_(None),
                Application.next_action_at.is_not(None),
                Application.next_action_at <= today + timedelta(days=within_days),
            )
            .order_by(Application.next_action_at.asc(), Application.id.asc())
        )
        return list(self.session.scalars(statement))

    def update(self, application_id: int, **changes: Any) -> Application:
        """Change any of ``UPDATABLE_FIELDS``. The Next Action must end up with both a date and
        a description, or neither."""
        _reject_unknown(changes)
        application = self.get(application_id)
        _require_complete_next_action(
            changes.get("next_action_at", application.next_action_at),
            changes.get("next_action_description", application.next_action_description),
        )
        if "organization_id" in changes:
            self._require_organization(changes["organization_id"])
        for field, value in changes.items():
            setattr(application, field, value)
        self.session.flush()
        return application

    def archive(self, application_id: int) -> Application:
        application = self.get(application_id)
        application.archived_at = utc_now()
        self.session.flush()
        return application

    def archive_many(self, application_ids: Collection[int]) -> list[Application]:
        """Archive every given Application; ones already Archived keep their archive date."""
        applications = self._get_many(application_ids)
        now = utc_now()
        for application in applications:
            if application.archived_at is None:
                application.archived_at = now
        self.session.flush()
        return applications

    def restore(self, application_id: int) -> Application:
        """Make an Archived Application Active again; refused while its Organization is
        Archived."""
        return self.restore_many([application_id])[0]

    def restore_many(self, application_ids: Collection[int]) -> list[Application]:
        """Restore every given Application; Active ones are left as they are. Refused as a
        whole while any of their Organizations is Archived."""
        applications = self._get_many(application_ids)
        archived_organizations = sorted(
            {
                application.organization.name
                for application in applications
                if application.archived_at is not None
                and application.organization.archived_at is not None
            }
        )
        if archived_organizations:
            names = ", ".join(archived_organizations)
            verb, pronoun = ("is", "it") if len(archived_organizations) == 1 else ("are", "them")
            raise OrganizationArchivedError(f"{names} {verb} archived; restore {pronoun} first")
        for application in applications:
            application.archived_at = None
        self.session.flush()
        return applications

    def delete(self, application_id: int) -> None:
        """Delete an Application and its Application Events for good."""
        self.session.delete(self.get(application_id))
        self.session.flush()

    # Application Events

    def get_event(self, event_id: int) -> ApplicationEvent:
        event = self.session.get(ApplicationEvent, event_id)
        if event is None:
            raise NotFoundError(f"Application Event {event_id} was not found")
        return event

    def add_event(
        self,
        application_id: int,
        event_type: ApplicationEventType,
        *,
        occurred_at: datetime | None = None,
        notes: str | None = None,
        resulting_status: ApplicationStatus | None = None,
        next_action: NextActionChoice = NextActionChoice.KEEP,
        next_action_at: date | None = None,
        next_action_description: str | None = None,
    ) -> ApplicationEvent:
        """Append an Application Event; a status-bearing one sets the Pipeline Status
        (unless a Status Override is in effect), any other leaves it unchanged.

        ``resulting_status`` defaults to the status the event type implies (if any).
        ``next_action`` keeps, clears or replaces the Next Action in the same flush; a
        replacement takes ``next_action_at`` and ``next_action_description``, both required.
        """
        if next_action is NextActionChoice.REPLACE:
            if next_action_at is None or next_action_description is None:
                raise InvalidValueError(
                    "Replacing the Next Action needs both a date and a description"
                )
        elif next_action_at is not None or next_action_description is not None:
            raise InvalidValueError(
                f"A Next Action date or description is only taken when replacing it, not on "
                f"{next_action}"
            )
        application = self.get(application_id)
        if next_action is NextActionChoice.CLEAR:
            application.next_action_at = None
            application.next_action_description = None
        elif next_action is NextActionChoice.REPLACE:
            application.next_action_at = next_action_at
            application.next_action_description = next_action_description
        status = resulting_status or status_for_event(event_type)
        event = ApplicationEvent(
            application=application,
            event_type=event_type,
            occurred_at=occurred_at,
            notes=notes,
            resulting_status=status,
        )
        self.session.add(event)
        if status is not None and not application.status_overridden:
            application.current_status = status
        self.session.flush()
        return event

    def add_event_to_many(
        self,
        application_ids: Collection[int],
        event_type: ApplicationEventType,
        *,
        occurred_at: datetime | None = None,
        notes: str | None = None,
    ) -> list[Application]:
        """Append the same status-bearing Application Event to every given Application.

        Ones with a Status Override get the event but keep their pinned Pipeline Status.
        """
        if status_for_event(event_type) is None:
            raise InvalidValueError(
                f"{event_type} does not set a Pipeline Status; a bulk status change needs one"
            )
        applications = self._get_many(application_ids)
        for application in applications:
            self.add_event(application.id, event_type, occurred_at=occurred_at, notes=notes)
        return applications

    def list_events(self, application_id: int) -> list[ApplicationEvent]:
        """An Application's timeline, in the order the events were added."""
        return list(self.get(application_id).events)

    def update_event(self, event_id: int, **changes: Any) -> ApplicationEvent:
        """Change any of ``EVENT_UPDATABLE_FIELDS`` and re-derive the Pipeline Status.

        Changing ``event_type`` without a ``resulting_status`` re-derives the event's
        resulting status from the new type.
        """
        unknown = changes.keys() - EVENT_UPDATABLE_FIELDS
        if unknown:
            raise InvalidValueError(f"Application Event has no settable fields {sorted(unknown)}")
        event = self.get_event(event_id)
        if "event_type" in changes and changes.get("resulting_status") is None:
            changes["resulting_status"] = status_for_event(changes["event_type"])
        for field, value in changes.items():
            setattr(event, field, value)
        self.session.flush()
        self._derive_status(event.application)
        return event

    def delete_event(self, event_id: int) -> None:
        """Remove an Application Event and re-derive the Pipeline Status."""
        event = self.get_event(event_id)
        application = event.application
        application.events.remove(event)
        self.session.flush()
        self._derive_status(application)

    # Status Override

    def set_status_override(self, application_id: int, status: ApplicationStatus) -> Application:
        """Pin the Pipeline Status by hand; Application Events stop changing it."""
        application = self.get(application_id)
        application.current_status = status
        application.status_overridden = True
        self.session.flush()
        return application

    def clear_status_override(self, application_id: int) -> Application:
        """Resume event-derived Pipeline Status and recompute it now."""
        application = self.get(application_id)
        application.status_overridden = False
        self._derive_status(application)
        return application

    def _derive_status(self, application: Application) -> None:
        """Set the Pipeline Status from the latest-added status-bearing Application Event
        (``saved`` if there is none), unless a Status Override is in effect."""
        if application.status_overridden:
            return
        latest = self.session.scalar(
            select(ApplicationEvent.resulting_status)
            .where(
                ApplicationEvent.application_id == application.id,
                ApplicationEvent.resulting_status.is_not(None),
            )
            .order_by(ApplicationEvent.id.desc())
            .limit(1)
        )
        application.current_status = latest or ApplicationStatus.SAVED
        self.session.flush()

    def _get_many(self, application_ids: Collection[int]) -> list[Application]:
        """The given Applications in the given order; raises if any of them is missing."""
        ids = list(dict.fromkeys(application_ids))
        found = {
            application.id: application
            for application in self.session.scalars(
                select(Application).where(Application.id.in_(ids))
            )
        }
        missing = [i for i in ids if i not in found]
        if missing:
            raise NotFoundError(f"Applications {missing} were not found")
        return [found[i] for i in ids]

    def _require_organization(self, organization_id: int) -> None:
        if self.session.get(Organization, organization_id) is None:
            raise NotFoundError(f"Organization {organization_id} was not found")
