"""Contact use cases: CRUD and search, and the Involvements that link Contacts to
Applications."""

from collections.abc import Collection
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from tracker.domain import Application, Contact, Involvement, InvolvementKind, Organization
from tracker.services.errors import DuplicateInvolvementError, InvalidValueError, NotFoundError

UPDATABLE_FIELDS = frozenset(
    {"name", "title", "organization_id", "email", "phone", "linkedin_url", "notes"}
)


def _reject_unknown(fields: dict[str, Any]) -> None:
    unknown = fields.keys() - UPDATABLE_FIELDS
    if unknown:
        raise InvalidValueError(f"Contact has no settable fields {sorted(unknown)}")


class ContactService:
    """Operations on Contacts and Involvements. Methods flush; the caller owns the
    transaction."""

    def __init__(self, session: Session) -> None:
        self.session = session

    # Contacts

    def create(self, *, name: str, **fields: Any) -> Contact:
        """Create a Contact; ``fields`` are optional ``UPDATABLE_FIELDS``. Names need not be
        unique."""
        _reject_unknown(fields)
        if fields.get("organization_id") is not None:
            self._require_organization(fields["organization_id"])
        contact = Contact(name=name, **fields)
        self.session.add(contact)
        self.session.flush()
        return contact

    def get(self, contact_id: int) -> Contact:
        contact = self.session.get(Contact, contact_id)
        if contact is None:
            raise NotFoundError(f"Contact {contact_id} was not found")
        return contact

    def search(self, query: str = "", *, organization_id: int | None = None) -> list[Contact]:
        """Contacts whose name contains ``query`` (case-insensitive), optionally only those
        at one Organization; ordered by name, then oldest first."""
        statement = select(Contact).options(selectinload(Contact.organization))
        if query.strip():
            statement = statement.where(Contact.name.ilike(f"%{query.strip()}%"))
        if organization_id is not None:
            statement = statement.where(Contact.organization_id == organization_id)
        statement = statement.order_by(Contact.name, Contact.id)
        return list(self.session.scalars(statement))

    def update(self, contact_id: int, **changes: Any) -> Contact:
        """Change any of ``UPDATABLE_FIELDS``. Changing the Organization changes it for every
        Involvement: it is where the Contact works now."""
        _reject_unknown(changes)
        contact = self.get(contact_id)
        if changes.get("organization_id") is not None:
            self._require_organization(changes["organization_id"])
        for field, value in changes.items():
            setattr(contact, field, value)
        self.session.flush()
        return contact

    def delete(self, contact_id: int) -> None:
        """Delete a Contact and their Involvements; the Applications stay."""
        self.session.delete(self.get(contact_id))
        self.session.flush()

    # Involvements

    def involvements_of_application(self, application_id: int) -> list[Involvement]:
        """An Application's Involvements, grouped by Contact (by name), in the order added."""
        self._require_application(application_id)
        statement = (
            select(Involvement)
            .join(Involvement.contact)
            .where(Involvement.application_id == application_id)
            .options(selectinload(Involvement.contact).selectinload(Contact.organization))
            .order_by(Contact.name, Contact.id, Involvement.id)
        )
        return list(self.session.scalars(statement))

    def add_involvements(
        self, application_id: int, contact_id: int, kinds: Collection[InvolvementKind]
    ) -> list[Involvement]:
        """Give the Contact one Involvement of each kind on the Application, all or none.
        Refused if the Contact already has one of those kinds there."""
        self._require_application(application_id)
        contact = self.get(contact_id)
        wanted = list(dict.fromkeys(kinds))
        if not wanted:
            raise InvalidValueError("An Involvement needs at least one kind")
        existing = set(
            self.session.scalars(
                select(Involvement.kind).where(
                    Involvement.application_id == application_id,
                    Involvement.contact_id == contact_id,
                )
            )
        )
        clashes = [kind for kind in wanted if kind in existing]
        if clashes:
            listed = ", ".join(clashes)
            raise DuplicateInvolvementError(
                f"{contact.name} is already involved in Application {application_id} as {listed}"
            )
        involvements = [
            Involvement(contact=contact, application_id=application_id, kind=kind)
            for kind in wanted
        ]
        self.session.add_all(involvements)
        self.session.flush()
        return involvements

    def remove_involvement(self, application_id: int, involvement_id: int) -> None:
        """Remove one Involvement from the Application; the Contact stays."""
        involvement = self.session.get(Involvement, involvement_id)
        if involvement is None or involvement.application_id != application_id:
            raise NotFoundError(
                f"Involvement {involvement_id} was not found on Application {application_id}"
            )
        self.session.delete(involvement)
        self.session.flush()

    def _require_application(self, application_id: int) -> None:
        if self.session.get(Application, application_id) is None:
            raise NotFoundError(f"Application {application_id} was not found")

    def _require_organization(self, organization_id: int) -> None:
        if self.session.get(Organization, organization_id) is None:
            raise NotFoundError(f"Organization {organization_id} was not found")
