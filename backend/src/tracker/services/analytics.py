"""Analytics: how far Applications get, by Channel and by Referral, and weekly activity.

Everything is computed on request from the live data; nothing is stored. Archived
Applications count: Archiving tidies the active pipeline, it does not erase history.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from tracker.domain import (
    PIPELINE_STAGES,
    Application,
    ApplicationStatus,
    Channel,
    InvolvementKind,
    furthest_stage,
)
from tracker.services.errors import InvalidValueError

RESPONSE_STAGE = ApplicationStatus.SCREENING
INTERVIEW_STAGE = ApplicationStatus.INTERVIEW
OFFER_STAGE = ApplicationStatus.OFFER


@dataclass(frozen=True)
class StageCount:
    stage: ApplicationStatus
    reached: int
    """Applications whose Furthest Stage is this stage or a later one."""


@dataclass(frozen=True)
class Funnel:
    """How far a group of Applications got."""

    applications: int
    """Every Application in the group, ``saved`` ones included."""
    stages: list[StageCount]
    """One entry per pipeline stage, in order; the first (applied) is the rate denominator."""
    response_rate: float | None
    interview_rate: float | None
    offer_rate: float | None
    """Shares of the applied count; None when nothing in the group reached applied."""


@dataclass(frozen=True)
class ChannelFunnel:
    channel: Channel
    funnel: Funnel


@dataclass(frozen=True)
class WeekCount:
    week_start: date
    """The Monday the week starts on."""
    applications: int


@dataclass(frozen=True)
class AnalyticsReport:
    funnel: Funnel
    by_channel: list[ChannelFunnel]
    with_referral: Funnel
    without_referral: Funnel
    weekly: list[WeekCount]
    """Every week from the first to the last applied date, empty weeks included."""
    without_applied_date: int
    """Applications left out of ``weekly`` because they have no applied date."""
    applied_from: date | None = None
    applied_to: date | None = None


def application_furthest_stage(application: Application) -> ApplicationStatus | None:
    """The Furthest Stage of an Application, from its events, current Pipeline Status and
    applied date."""
    statuses = [event.resulting_status for event in application.events]
    statuses.append(application.current_status)
    return furthest_stage(statuses, applied=application.applied_at is not None)


def funnel(stages: Iterable[ApplicationStatus | None]) -> Funnel:
    """Count how many of the given Furthest Stages reached each pipeline stage."""
    reached_index = [PIPELINE_STAGES.index(stage) if stage else -1 for stage in stages]
    counts = [
        StageCount(stage, sum(1 for index in reached_index if index >= position))
        for position, stage in enumerate(PIPELINE_STAGES)
    ]
    applied = counts[0].reached

    def rate(stage: ApplicationStatus) -> float | None:
        if applied == 0:
            return None
        return counts[PIPELINE_STAGES.index(stage)].reached / applied

    return Funnel(
        applications=len(reached_index),
        stages=counts,
        response_rate=rate(RESPONSE_STAGE),
        interview_rate=rate(INTERVIEW_STAGE),
        offer_rate=rate(OFFER_STAGE),
    )


def _monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


class AnalyticsService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def report(
        self, *, applied_from: date | None = None, applied_to: date | None = None
    ) -> AnalyticsReport:
        """The analytics for every Application, Archived ones included. With a date range,
        only Applications applied within it (inclusive) count, so ones without an applied
        date are left out."""
        if applied_from and applied_to and applied_from > applied_to:
            raise InvalidValueError("applied_from must not be after applied_to")
        statement = select(Application).options(
            selectinload(Application.events), selectinload(Application.involvements)
        )
        if applied_from is not None:
            statement = statement.where(Application.applied_at >= applied_from)
        if applied_to is not None:
            statement = statement.where(Application.applied_at <= applied_to)
        applications = list(self.session.scalars(statement))

        stage_of = {a.id: application_furthest_stage(a) for a in applications}
        referred = {
            a.id
            for a in applications
            if any(i.kind is InvolvementKind.REFERRAL for i in a.involvements)
        }

        def group(members: Iterable[Application]) -> Funnel:
            return funnel(stage_of[a.id] for a in members)

        dated = [a.applied_at for a in applications if a.applied_at is not None]
        weekly: list[WeekCount] = []
        if dated:
            per_week: dict[date, int] = {}
            for day in dated:
                per_week[_monday(day)] = per_week.get(_monday(day), 0) + 1
            week, last = _monday(min(dated)), _monday(max(dated))
            while week <= last:
                weekly.append(WeekCount(week, per_week.get(week, 0)))
                week += timedelta(weeks=1)

        return AnalyticsReport(
            funnel=group(applications),
            by_channel=[
                ChannelFunnel(channel, group(a for a in applications if a.channel is channel))
                for channel in Channel
            ],
            with_referral=group(a for a in applications if a.id in referred),
            without_referral=group(a for a in applications if a.id not in referred),
            weekly=weekly,
            without_applied_date=len(applications) - len(dated),
            applied_from=applied_from,
            applied_to=applied_to,
        )
