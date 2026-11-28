"""Contacts (list/search, create, read, update, delete) and the Involvements that link them
to Applications."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from tracker.api.schemas.contacts import (
    ContactCreate,
    ContactDetail,
    ContactRead,
    ContactUpdate,
    InvolvementCreate,
    InvolvementRead,
)
from tracker.db import get_session
from tracker.domain import Contact, Involvement
from tracker.services import ContactService

router = APIRouter(tags=["contacts"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.get("/contacts", response_model=list[ContactRead])
def list_contacts(
    session: SessionDep,
    q: Annotated[str, Query(description="Case-insensitive substring of the name")] = "",
    organization_id: Annotated[
        int | None, Query(description="Only Contacts who work at this Organization now")
    ] = None,
) -> list[Contact]:
    """Contacts ordered by name."""
    return ContactService(session).search(q, organization_id=organization_id)


@router.post("/contacts", response_model=ContactDetail, status_code=status.HTTP_201_CREATED)
def create_contact(body: ContactCreate, session: SessionDep) -> Contact:
    contact = ContactService(session).create(**body.model_dump())
    session.commit()
    return contact


@router.get("/contacts/{contact_id}", response_model=ContactDetail)
def get_contact(contact_id: int, session: SessionDep) -> Contact:
    return ContactService(session).get(contact_id)


@router.patch("/contacts/{contact_id}", response_model=ContactDetail)
def update_contact(contact_id: int, body: ContactUpdate, session: SessionDep) -> Contact:
    """Change only the fields sent."""
    contact = ContactService(session).update(contact_id, **body.model_dump(exclude_unset=True))
    session.commit()
    return contact


@router.delete("/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contact(contact_id: int, session: SessionDep) -> Response:
    """Delete a Contact and their Involvements; the Applications stay."""
    ContactService(session).delete(contact_id)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/applications/{application_id}/involvements", response_model=list[InvolvementRead])
def list_involvements(application_id: int, session: SessionDep) -> list[Involvement]:
    """Who is involved in the Application and how, grouped by Contact."""
    return ContactService(session).involvements_of_application(application_id)


@router.post(
    "/applications/{application_id}/involvements",
    response_model=list[InvolvementRead],
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "The Contact already has one of those kinds here"}},
)
def add_involvements(
    application_id: int, body: InvolvementCreate, session: SessionDep
) -> list[Involvement]:
    """Involve a Contact in the Application in each of the given ways, all or none."""
    involvements = ContactService(session).add_involvements(
        application_id, body.contact_id, body.kinds
    )
    session.commit()
    return involvements


@router.delete(
    "/applications/{application_id}/involvements/{involvement_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_involvement(application_id: int, involvement_id: int, session: SessionDep) -> Response:
    """Remove one Involvement; the Contact stays."""
    ContactService(session).remove_involvement(application_id, involvement_id)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
