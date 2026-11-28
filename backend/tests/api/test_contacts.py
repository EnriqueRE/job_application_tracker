"""Contacts and Involvements: the people on an Application and how they took part."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tracker.domain import Channel, Organization, OrganizationType
from tracker.services import (
    ApplicationService,
    ContactService,
    OrganizationInUseError,
    OrganizationService,
)


@pytest.fixture
def acme(db_session: Session) -> Organization:
    return OrganizationService(db_session).create(
        name="Acme", organization_type=OrganizationType.COMPANY
    )


@pytest.fixture
def hays(db_session: Session) -> Organization:
    return OrganizationService(db_session).create(
        name="Hays", organization_type=OrganizationType.RECRUITING_FIRM
    )


@pytest.fixture
def application_id(db_session: Session, acme: Organization) -> int:
    return (
        ApplicationService(db_session)
        .create(organization_id=acme.id, role="Engineer", channel=Channel.OTHER)
        .id
    )


def create_contact(client: TestClient, **fields: Any) -> dict[str, Any]:
    response = client.post("/api/contacts", json={"name": "Jane Doe", **fields})
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def involve(client: TestClient, application_id: int, contact_id: int, *kinds: str) -> Any:
    return client.post(
        f"/api/applications/{application_id}/involvements",
        json={"contact_id": contact_id, "kinds": list(kinds)},
    )


def kinds_on(client: TestClient, application_id: int) -> list[tuple[str, str]]:
    response = client.get(f"/api/applications/{application_id}/involvements")
    assert response.status_code == 200, response.text
    return [(row["contact"]["name"], row["kind"]) for row in response.json()]


# Contacts


def test_a_contact_is_created_with_every_field_and_found_by_name(
    client: TestClient, hays: Organization
) -> None:
    created = create_contact(
        client,
        name="  Jane Doe ",
        title="Senior Recruiter",
        organization_id=hays.id,
        email="jane@hays.example",
        phone="+34 600 000 000",
        linkedin_url="https://www.linkedin.com/in/janedoe",
        notes="Prefers WhatsApp",
    )
    create_contact(client, name="Alex Smith")

    assert created["name"] == "Jane Doe"
    assert created["organization"] == {
        "id": hays.id,
        "name": "Hays",
        "organization_type": "recruiting_firm",
    }
    assert created["involvements"] == []
    found = client.get("/api/contacts", params={"q": "jane"}).json()
    assert [contact["name"] for contact in found] == ["Jane Doe"]


def test_contacts_need_not_have_unique_names_or_an_organization(client: TestClient) -> None:
    first = create_contact(client, name="Alex Smith")
    second = create_contact(client, name="Alex Smith")

    assert first["id"] != second["id"]
    assert first["organization"] is None


@pytest.mark.parametrize(
    "fields",
    [
        {"name": "  "},
        {"email": "not-an-email"},
        {"linkedin_url": "linkedin.com/in/jane"},
        {"organization_id": 999_999},
    ],
    ids=["blank name", "bad email", "bad LinkedIn URL", "missing Organization"],
)
def test_invalid_contacts_are_refused(client: TestClient, fields: dict[str, Any]) -> None:
    response = client.post("/api/contacts", json={"name": "Jane Doe", **fields})

    assert response.status_code in (404, 422), response.text
    assert client.get("/api/contacts").json() == []


def test_contacts_are_listed_by_their_organization(
    client: TestClient, acme: Organization, hays: Organization
) -> None:
    create_contact(client, name="Jane Doe", organization_id=hays.id)
    create_contact(client, name="Sam Lee", organization_id=acme.id)

    at_hays = client.get("/api/contacts", params={"organization_id": hays.id}).json()

    assert [contact["name"] for contact in at_hays] == ["Jane Doe"]


def test_changing_a_contacts_organization_changes_it_everywhere(
    client: TestClient, acme: Organization, hays: Organization, application_id: int
) -> None:
    """A Contact's Organization is where they work now, not where they worked then."""
    jane = create_contact(client, organization_id=hays.id)
    involve(client, application_id, jane["id"], "recruiter")

    moved = client.patch(f"/api/contacts/{jane['id']}", json={"organization_id": acme.id})

    assert moved.status_code == 200, moved.text
    [row] = client.get(f"/api/applications/{application_id}/involvements").json()
    assert row["contact"]["organization"]["name"] == "Acme"


# Involvements


def test_a_contact_from_another_organization_can_be_involved(
    client: TestClient, hays: Organization, application_id: int
) -> None:
    jane = create_contact(client, organization_id=hays.id)

    response = involve(client, application_id, jane["id"], "recruiter", "interviewer")

    assert response.status_code == 201, response.text
    assert kinds_on(client, application_id) == [
        ("Jane Doe", "recruiter"),
        ("Jane Doe", "interviewer"),
    ]


def test_the_same_kind_twice_is_refused_and_nothing_is_added(
    client: TestClient, application_id: int
) -> None:
    jane = create_contact(client)
    involve(client, application_id, jane["id"], "referral")

    response = involve(client, application_id, jane["id"], "interviewer", "referral")

    assert response.status_code == 409, response.text
    assert "referral" in response.json()["detail"]
    assert kinds_on(client, application_id) == [("Jane Doe", "referral")]


def test_a_contact_detail_lists_involvements_across_applications(
    client: TestClient, db_session: Session, acme: Organization, application_id: int
) -> None:
    other = (
        ApplicationService(db_session)
        .create(organization_id=acme.id, role="Lead", channel=Channel.OTHER)
        .id
    )
    jane = create_contact(client)
    involve(client, application_id, jane["id"], "outreach", "referral")
    involve(client, other, jane["id"], "interviewer")

    detail = client.get(f"/api/contacts/{jane['id']}").json()

    assert [(row["application"]["role"], row["kind"]) for row in detail["involvements"]] == [
        ("Engineer", "outreach"),
        ("Engineer", "referral"),
        ("Lead", "interviewer"),
    ]
    assert detail["involvements"][0]["application"]["organization"]["name"] == "Acme"


def test_removing_an_involvement_keeps_the_contact(client: TestClient, application_id: int) -> None:
    jane = create_contact(client)
    [involvement] = involve(client, application_id, jane["id"], "other").json()

    response = client.delete(f"/api/applications/{application_id}/involvements/{involvement['id']}")

    assert response.status_code == 204, response.text
    assert kinds_on(client, application_id) == []
    assert client.get(f"/api/contacts/{jane['id']}").status_code == 200


def test_an_involvement_is_only_removed_through_its_own_application(
    client: TestClient, db_session: Session, acme: Organization, application_id: int
) -> None:
    other = (
        ApplicationService(db_session)
        .create(organization_id=acme.id, role="Lead", channel=Channel.OTHER)
        .id
    )
    jane = create_contact(client)
    [involvement] = involve(client, application_id, jane["id"], "other").json()

    response = client.delete(f"/api/applications/{other}/involvements/{involvement['id']}")

    assert response.status_code == 404, response.text
    assert kinds_on(client, application_id) == [("Jane Doe", "other")]


# Deleting


def test_deleting_a_contact_removes_their_involvements_and_keeps_the_application(
    client: TestClient, application_id: int
) -> None:
    jane = create_contact(client)
    involve(client, application_id, jane["id"], "referral")

    response = client.delete(f"/api/contacts/{jane['id']}")

    assert response.status_code == 204, response.text
    assert kinds_on(client, application_id) == []
    assert client.get(f"/api/applications/{application_id}").status_code == 200


def test_deleting_an_application_removes_its_involvements_and_keeps_the_contact(
    client: TestClient, db_session: Session, application_id: int
) -> None:
    jane = create_contact(client)
    involve(client, application_id, jane["id"], "referral")

    ApplicationService(db_session).delete(application_id)
    db_session.expire_all()

    assert client.get(f"/api/contacts/{jane['id']}").json()["involvements"] == []


def test_an_organization_with_contacts_cannot_be_deleted(
    db_session: Session, hays: Organization
) -> None:
    ContactService(db_session).create(name="Jane Doe", organization_id=hays.id)

    with pytest.raises(OrganizationInUseError, match="Hays has 1 Contact"):
        OrganizationService(db_session).delete(hays.id)


def test_archiving_an_organization_leaves_its_contacts_pointing_at_it(
    client: TestClient, hays: Organization
) -> None:
    jane = create_contact(client, organization_id=hays.id)

    response = client.post(f"/api/organizations/{hays.id}/archive")

    assert response.status_code == 200, response.text
    assert client.get(f"/api/contacts/{jane['id']}").json()["organization"]["id"] == hays.id


def test_recruiter_is_no_longer_an_organization_type(client: TestClient) -> None:
    response = client.post(
        "/api/organizations", json={"name": "Jane Doe", "organization_type": "recruiter"}
    )

    assert response.status_code == 422, response.text
