"""Next Actions: a date plus a description, kept, cleared or replaced when an event is logged."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tracker.domain import Channel, Organization, OrganizationType
from tracker.services import ApplicationService, OrganizationService

CHASE = {"next_action_at": "2026-12-03", "next_action_description": "Chase recruiter"}


@pytest.fixture
def acme(db_session: Session) -> Organization:
    return OrganizationService(db_session).create(
        name="Acme", organization_type=OrganizationType.COMPANY
    )


def create(client: TestClient, acme: Organization, **fields: Any) -> dict[str, Any]:
    response = client.post(
        "/api/applications",
        json={"organization_id": acme.id, "role": "Engineer", "channel": "other", **fields},
    )
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def get(client: TestClient, application_id: int) -> dict[str, Any]:
    response = client.get(f"/api/applications/{application_id}")
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def next_action(application: dict[str, Any]) -> tuple[str | None, str | None]:
    return application["next_action_at"], application["next_action_description"]


def add_event(client: TestClient, application_id: int, **body: Any) -> Any:
    return client.post(f"/api/applications/{application_id}/events", json=body)


# Setting a Next Action


def test_a_next_action_is_stored_and_listed_with_its_description(
    client: TestClient, acme: Organization
) -> None:
    created = create(client, acme, **CHASE)

    assert next_action(created) == ("2026-12-03", "Chase recruiter")
    [listed] = client.get("/api/applications").json()
    assert next_action(listed) == ("2026-12-03", "Chase recruiter")


@pytest.mark.parametrize(
    "fields",
    [
        {"next_action_at": "2026-12-03"},
        {"next_action_description": "Chase recruiter"},
        {"next_action_at": "2026-12-03", "next_action_description": "   "},
    ],
    ids=["date only", "description only", "blank description"],
)
def test_create_refuses_an_incomplete_next_action(
    client: TestClient, acme: Organization, fields: dict[str, str]
) -> None:
    response = client.post(
        "/api/applications",
        json={"organization_id": acme.id, "role": "Engineer", "channel": "other", **fields},
    )

    assert response.status_code == 422, response.text
    assert client.get("/api/applications").json() == []


def test_the_description_is_trimmed(client: TestClient, acme: Organization) -> None:
    created = create(
        client, acme, next_action_at="2026-12-03", next_action_description="  Send take-home "
    )

    assert created["next_action_description"] == "Send take-home"


def test_patch_can_move_the_date_alone_and_clear_both_together(
    client: TestClient, acme: Organization
) -> None:
    application_id = create(client, acme, **CHASE)["id"]

    moved = client.patch(
        f"/api/applications/{application_id}", json={"next_action_at": "2026-12-10"}
    )
    assert moved.status_code == 200, moved.text
    assert next_action(moved.json()) == ("2026-12-10", "Chase recruiter")

    cleared = client.patch(
        f"/api/applications/{application_id}",
        json={"next_action_at": None, "next_action_description": None},
    )
    assert cleared.status_code == 200, cleared.text
    assert next_action(cleared.json()) == (None, None)


@pytest.mark.parametrize(
    "changes",
    [{"next_action_at": None}, {"next_action_description": None}],
    ids=["clearing the date only", "clearing the description only"],
)
def test_patch_refuses_leaving_half_a_next_action(
    client: TestClient, acme: Organization, changes: dict[str, None]
) -> None:
    application_id = create(client, acme, **CHASE)["id"]

    response = client.patch(f"/api/applications/{application_id}", json=changes)

    assert response.status_code == 422, response.text
    assert next_action(get(client, application_id)) == ("2026-12-03", "Chase recruiter")


def test_patch_refuses_a_date_on_an_application_without_a_next_action(
    client: TestClient, acme: Organization
) -> None:
    application_id = create(client, acme)["id"]

    response = client.patch(
        f"/api/applications/{application_id}", json={"next_action_at": "2026-12-03"}
    )

    assert response.status_code == 422, response.text


# Logging an Application Event


def test_an_event_keeps_the_next_action_by_default(client: TestClient, acme: Organization) -> None:
    application_id = create(client, acme, **CHASE)["id"]

    response = add_event(client, application_id, event_type="note")

    assert response.status_code == 201, response.text
    assert next_action(get(client, application_id)) == ("2026-12-03", "Chase recruiter")


def test_an_event_can_clear_the_next_action(client: TestClient, acme: Organization) -> None:
    application_id = create(client, acme, **CHASE)["id"]

    response = add_event(
        client, application_id, event_type="rejected", next_action={"choice": "clear"}
    )

    assert response.status_code == 201, response.text
    application = get(client, application_id)
    assert next_action(application) == (None, None)
    assert application["current_status"] == "rejected"


def test_an_event_can_replace_the_next_action(client: TestClient, acme: Organization) -> None:
    application_id = create(client, acme, **CHASE)["id"]

    response = add_event(
        client,
        application_id,
        event_type="follow_up",
        next_action={"choice": "replace", "at": "2026-12-12", "description": "Chase again"},
    )

    assert response.status_code == 201, response.text
    application = get(client, application_id)
    assert next_action(application) == ("2026-12-12", "Chase again")
    assert [event["event_type"] for event in application["events"]] == ["follow_up"]


def test_an_event_can_set_a_first_next_action(client: TestClient, acme: Organization) -> None:
    application_id = create(client, acme)["id"]

    response = add_event(
        client,
        application_id,
        event_type="applied",
        next_action={"choice": "replace", "at": "2026-12-12", "description": "Follow up"},
    )

    assert response.status_code == 201, response.text
    assert next_action(get(client, application_id)) == ("2026-12-12", "Follow up")


@pytest.mark.parametrize(
    "change",
    [
        {"choice": "replace", "at": "2026-12-12"},
        {"choice": "replace", "description": "Chase again"},
        {"choice": "keep", "at": "2026-12-12", "description": "Chase again"},
        {"choice": "clear", "description": "Chase again"},
    ],
    ids=[
        "replace without description",
        "replace without date",
        "keep with new values",
        "clear with a description",
    ],
)
def test_a_refused_next_action_change_adds_no_event(
    client: TestClient, acme: Organization, change: dict[str, str]
) -> None:
    application_id = create(client, acme, **CHASE)["id"]

    response = add_event(client, application_id, event_type="follow_up", next_action=change)

    assert response.status_code == 422, response.text
    application = get(client, application_id)
    assert application["events"] == []
    assert next_action(application) == ("2026-12-03", "Chase recruiter")


def test_event_types_report_the_next_action_choice_they_start_on(client: TestClient) -> None:
    response = client.get("/api/application-event-types")

    assert response.status_code == 200, response.text
    types = {row["event_type"]: row for row in response.json()}
    starts_on_clear = {t for t, row in types.items() if row["next_action_default"] == "clear"}
    assert starts_on_clear == {"rejected", "withdrawn", "closed", "no_response"}
    assert {row["next_action_default"] for row in types.values()} == {"clear", "keep"}
    assert types["offer"]["next_action_default"] == "keep"
    assert types["applied"]["resulting_status"] == "applied"
    assert types["note"]["resulting_status"] is None


# Archiving and Bulk Actions leave the Next Action alone


def test_archive_and_restore_keep_the_next_action(client: TestClient, acme: Organization) -> None:
    application_id = create(client, acme, **CHASE)["id"]

    archived = client.post(f"/api/applications/{application_id}/archive")
    assert archived.status_code == 200, archived.text
    assert next_action(get(client, application_id)) == ("2026-12-03", "Chase recruiter")

    restored = client.post(
        "/api/applications/bulk/restore", json={"application_ids": [application_id]}
    )
    assert restored.status_code == 200, restored.text
    assert next_action(get(client, application_id)) == ("2026-12-03", "Chase recruiter")


def test_bulk_status_change_keeps_the_next_action_even_for_an_outcome(
    client: TestClient, acme: Organization
) -> None:
    application_id = create(client, acme, **CHASE)["id"]

    response = client.post(
        "/api/applications/bulk/status",
        json={"application_ids": [application_id], "event_type": "no_response"},
    )

    assert response.status_code == 200, response.text
    assert next_action(get(client, application_id)) == ("2026-12-03", "Chase recruiter")


def test_the_database_refuses_half_a_next_action(db_session: Session, acme: Organization) -> None:
    """The rule holds below the service too, so no code path can store half a Next Action."""
    application = ApplicationService(db_session).create(
        organization_id=acme.id, role="Engineer", channel=Channel.OTHER
    )
    application.next_action_description = "Chase recruiter"

    with pytest.raises(IntegrityError):
        db_session.flush()
