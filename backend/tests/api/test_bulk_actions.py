"""Bulk Actions: one status change, archive or restore applied to several Applications,
all of them or none."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tracker.domain import Organization, OrganizationType
from tracker.services import OrganizationService


@pytest.fixture
def acme(db_session: Session) -> Organization:
    return OrganizationService(db_session).create(
        name="Acme Corp", organization_type=OrganizationType.COMPANY
    )


def create(client: TestClient, organization: Organization, role: str = "Engineer") -> int:
    response = client.post(
        "/api/applications",
        json={"organization_id": organization.id, "role": role, "channel": "other"},
    )
    assert response.status_code == 201, response.text
    application_id: int = response.json()["id"]
    return application_id


def detail(client: TestClient, application_id: int) -> dict[str, Any]:
    body: dict[str, Any] = client.get(f"/api/applications/{application_id}").json()
    return body


def test_bulk_archive_archives_the_active_ones_and_leaves_archived_ones_as_they_were(
    client: TestClient, acme: Organization
) -> None:
    first, second, already = (create(client, acme) for _ in range(3))
    archived_at = client.post(f"/api/applications/{already}/archive").json()["archived_at"]

    response = client.post(
        "/api/applications/bulk/archive", json={"application_ids": [first, second, already]}
    )

    assert response.status_code == 200, response.text
    returned = {a["id"]: a for a in response.json()["applications"]}
    assert set(returned) == {first, second, already}
    assert detail(client, first)["archived_at"] is not None
    assert detail(client, second)["archived_at"] is not None
    assert detail(client, already)["archived_at"] == archived_at
    assert client.get("/api/applications").json() == []


def test_a_bulk_action_with_a_missing_application_changes_nothing(
    client: TestClient, acme: Organization
) -> None:
    present = create(client, acme)

    response = client.post(
        "/api/applications/bulk/archive", json={"application_ids": [present, 999_999]}
    )

    assert response.status_code == 404
    assert "999999" in response.json()["detail"]
    assert detail(client, present)["archived_at"] is None


def test_a_bulk_action_needs_at_least_one_application(client: TestClient) -> None:
    response = client.post("/api/applications/bulk/archive", json={"application_ids": []})

    assert response.status_code == 422


def test_bulk_restore_restores_the_archived_ones_and_leaves_active_ones_alone(
    client: TestClient, acme: Organization
) -> None:
    archived, active = create(client, acme, "Old"), create(client, acme, "Current")
    client.post(f"/api/applications/{archived}/archive")

    response = client.post(
        "/api/applications/bulk/restore", json={"application_ids": [archived, active]}
    )

    assert response.status_code == 200, response.text
    assert [a["id"] for a in response.json()["applications"]] == [archived, active]
    assert sorted(a["role"] for a in client.get("/api/applications").json()) == [
        "Current",
        "Old",
    ]


def test_bulk_restore_is_refused_naming_each_archived_organization(
    client: TestClient, db_session: Session, acme: Organization
) -> None:
    globex = OrganizationService(db_session).create(
        name="Globex", organization_type=OrganizationType.COMPANY
    )
    at_acme, at_globex = create(client, acme), create(client, globex)
    client.post("/api/applications/bulk/archive", json={"application_ids": [at_acme, at_globex]})
    client.post(f"/api/organizations/{globex.id}/archive")

    response = client.post(
        "/api/applications/bulk/restore", json={"application_ids": [at_acme, at_globex]}
    )

    assert response.status_code == 409
    assert "Globex" in response.json()["detail"]
    assert "Acme" not in response.json()["detail"]
    assert detail(client, at_acme)["archived_at"] is not None


def test_bulk_status_change_adds_the_same_event_to_each_application(
    client: TestClient, acme: Organization
) -> None:
    active, archived = create(client, acme), create(client, acme)
    client.post(f"/api/applications/{archived}/archive")

    response = client.post(
        "/api/applications/bulk/status",
        json={
            "application_ids": [active, archived],
            "event_type": "no_response",
            "occurred_at": "2026-11-20T09:00:00Z",
            "notes": "Gone quiet after three weeks",
        },
    )

    assert response.status_code == 200, response.text
    assert [a["current_status"] for a in response.json()["applications"]] == [
        "no_response",
        "no_response",
    ]
    assert response.json()["kept_override_ids"] == []
    for application_id in (active, archived):
        [event] = detail(client, application_id)["events"]
        assert event["event_type"] == "no_response"
        assert event["occurred_at"] == "2026-11-20T09:00:00Z"
        assert event["notes"] == "Gone quiet after three weeks"
    assert detail(client, archived)["archived_at"] is not None


def test_bulk_status_change_keeps_a_status_override_and_reports_it(
    client: TestClient, acme: Organization
) -> None:
    plain, pinned = create(client, acme), create(client, acme)
    client.put(f"/api/applications/{pinned}/status-override", json={"status": "offer"})

    response = client.post(
        "/api/applications/bulk/status",
        json={"application_ids": [plain, pinned], "event_type": "rejected"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["kept_override_ids"] == [pinned]
    assert detail(client, plain)["current_status"] == "rejected"
    pinned_detail = detail(client, pinned)
    assert pinned_detail["current_status"] == "offer"
    assert [e["event_type"] for e in pinned_detail["events"]] == ["rejected"]


@pytest.mark.parametrize("event_type", ["contacted", "follow_up", "note"])
def test_bulk_status_change_only_takes_status_bearing_event_types(
    client: TestClient, acme: Organization, event_type: str
) -> None:
    application = create(client, acme)

    response = client.post(
        "/api/applications/bulk/status",
        json={"application_ids": [application], "event_type": event_type},
    )

    assert response.status_code == 422
    assert detail(client, application)["events"] == []
