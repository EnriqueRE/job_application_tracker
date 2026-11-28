"""Analytics and Channels: how far Applications get, by Channel and Referral, per week."""

from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tracker.domain import (
    Application,
    ApplicationEventType,
    ApplicationStatus,
    Channel,
    InvolvementKind,
    Organization,
    OrganizationType,
)
from tracker.services import ApplicationService, ContactService, OrganizationService


@pytest.fixture
def acme(db_session: Session) -> Organization:
    return OrganizationService(db_session).create(
        name="Acme", organization_type=OrganizationType.COMPANY
    )


@pytest.fixture
def make(db_session: Session, acme: Organization) -> Any:
    service = ApplicationService(db_session)

    def make(
        *events: ApplicationEventType,
        channel: Channel = Channel.LINKEDIN,
        applied_at: date | None = date(2026, 11, 2),
        override: ApplicationStatus | None = None,
    ) -> Application:
        application = service.create(
            organization_id=acme.id, role="Engineer", channel=channel, applied_at=applied_at
        )
        for event_type in events:
            service.add_event(application.id, event_type)
        if override is not None:
            service.set_status_override(application.id, override)
        return application

    return make


def report(client: TestClient, **params: str) -> dict[str, Any]:
    response = client.get("/api/analytics", params=params)
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def reached(funnel: dict[str, Any]) -> dict[str, int]:
    return {row["stage"]: row["reached"] for row in funnel["stages"]}


E = ApplicationEventType


# The funnel


def test_the_funnel_counts_how_far_applications_got(client: TestClient, make: Any) -> None:
    make(E.APPLIED, E.NO_RESPONSE)
    make(E.APPLIED, E.SCREENING, E.REJECTED)
    make(E.APPLIED, E.INTERVIEW_COMPLETED, E.REJECTED)
    make(E.APPLIED, E.OFFER)

    funnel = report(client)["funnel"]

    assert reached(funnel) == {
        "applied": 4,
        "screening": 3,
        "interview": 2,
        "technical_interview": 1,
        "final_interview": 1,
        "offer": 1,
    }
    assert funnel["response_rate"] == pytest.approx(0.75)
    assert funnel["interview_rate"] == pytest.approx(0.5)
    assert funnel["offer_rate"] == pytest.approx(0.25)


def test_saved_applications_count_towards_no_rate(client: TestClient, make: Any) -> None:
    make(E.APPLIED, E.SCREENING)
    make(applied_at=None)

    funnel = report(client)["funnel"]

    assert funnel["applications"] == 2
    assert reached(funnel)["applied"] == 1
    assert funnel["response_rate"] == pytest.approx(1.0)


def test_rates_are_null_when_nothing_was_applied_for(client: TestClient, make: Any) -> None:
    make(applied_at=None)

    funnel = report(client)["funnel"]

    assert funnel["response_rate"] is None
    assert funnel["offer_rate"] is None


def test_archived_applications_still_count(
    client: TestClient, db_session: Session, make: Any
) -> None:
    archived = make(E.APPLIED, E.SCREENING, E.REJECTED)
    ApplicationService(db_session).archive(archived.id)

    assert reached(report(client)["funnel"])["screening"] == 1


def test_a_status_override_counts_as_reached(client: TestClient, make: Any) -> None:
    make(E.APPLIED, override=ApplicationStatus.FINAL_INTERVIEW)

    assert reached(report(client)["funnel"])["final_interview"] == 1


# Channels and Referrals


def test_rates_are_reported_per_channel(client: TestClient, make: Any) -> None:
    make(E.APPLIED, E.SCREENING, channel=Channel.LINKEDIN)
    make(E.APPLIED, channel=Channel.LINKEDIN)
    make(E.APPLIED, channel=Channel.COMPANY_WEBSITE)

    by_channel = {row["channel"]: row["funnel"] for row in report(client)["by_channel"]}

    assert list(by_channel) == [
        "linkedin",
        "company_website",
        "job_portal",
        "recruiting_firm",
        "other",
    ]
    assert by_channel["linkedin"]["response_rate"] == pytest.approx(0.5)
    assert by_channel["company_website"]["response_rate"] == pytest.approx(0.0)
    assert by_channel["job_portal"]["applications"] == 0


def test_applications_with_a_referral_are_compared_with_those_without(
    client: TestClient, db_session: Session, make: Any
) -> None:
    referred = make(E.APPLIED, E.INTERVIEW_SCHEDULED)
    reached_out = make(E.APPLIED)
    make(E.APPLIED)
    contacts = ContactService(db_session)
    friend = contacts.create(name="Sam Lee")
    contacts.add_involvements(referred.id, friend.id, [InvolvementKind.REFERRAL])
    contacts.add_involvements(reached_out.id, friend.id, [InvolvementKind.OUTREACH])

    result = report(client)

    assert result["with_referral"]["applications"] == 1
    assert result["with_referral"]["interview_rate"] == pytest.approx(1.0)
    assert result["without_referral"]["applications"] == 2
    assert result["without_referral"]["interview_rate"] == pytest.approx(0.0)


# Weekly activity and the date range


def test_weekly_activity_counts_by_week_including_empty_weeks(
    client: TestClient, make: Any
) -> None:
    make(E.APPLIED, applied_at=date(2026, 11, 2))  # Monday
    make(E.APPLIED, applied_at=date(2026, 11, 8))  # Sunday, same week
    make(E.APPLIED, applied_at=date(2026, 11, 18))
    make(applied_at=None)

    result = report(client)

    assert result["weekly"] == [
        {"week_start": "2026-11-02", "applications": 2},
        {"week_start": "2026-11-09", "applications": 0},
        {"week_start": "2026-11-16", "applications": 1},
    ]
    assert result["without_applied_date"] == 1


def test_a_date_range_keeps_only_applications_applied_within_it(
    client: TestClient, make: Any
) -> None:
    make(E.APPLIED, E.SCREENING, applied_at=date(2026, 10, 1))
    make(E.APPLIED, applied_at=date(2026, 11, 2))
    make(applied_at=None)

    result = report(client, applied_from="2026-11-01", applied_to="2026-11-30")

    assert result["funnel"]["applications"] == 1
    assert result["funnel"]["response_rate"] == pytest.approx(0.0)
    assert result["without_applied_date"] == 0


def test_a_reversed_date_range_is_refused(client: TestClient) -> None:
    response = client.get(
        "/api/analytics", params={"applied_from": "2026-12-01", "applied_to": "2026-11-01"}
    )

    assert response.status_code == 422, response.text


# Channel on Applications


def test_a_channel_is_required_to_create_an_application(
    client: TestClient, acme: Organization
) -> None:
    response = client.post("/api/applications", json={"organization_id": acme.id, "role": "x"})

    assert response.status_code == 422, response.text
    assert response.json()["detail"][0]["loc"][-1] == "channel"


def test_a_channel_can_be_changed_but_not_cleared(client: TestClient, make: Any) -> None:
    application = make()
    url = f"/api/applications/{application.id}"

    changed = client.patch(url, json={"channel": "recruiting_firm"})
    assert changed.status_code == 200, changed.text
    assert changed.json()["channel"] == "recruiting_firm"
    assert client.patch(url, json={"channel": None}).status_code == 422


def test_the_list_filters_by_channel(client: TestClient, make: Any) -> None:
    make(channel=Channel.OTHER)
    make(channel=Channel.LINKEDIN)
    make(channel=Channel.JOB_PORTAL)

    response = client.get("/api/applications", params={"channel": ["other", "job_portal"]})

    assert sorted(row["channel"] for row in response.json()) == ["job_portal", "other"]
