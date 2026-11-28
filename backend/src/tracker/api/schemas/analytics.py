"""Response models for Analytics."""

from datetime import date

from pydantic import BaseModel, ConfigDict

from tracker.domain import ApplicationStatus, Channel


class StageCountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    stage: ApplicationStatus
    reached: int
    """Applications whose Furthest Stage is this stage or a later one."""


class FunnelRead(BaseModel):
    """How far a group of Applications got. Rates are shares of the applied count (the first
    stage), null when nothing in the group reached applied."""

    model_config = ConfigDict(from_attributes=True)

    applications: int
    stages: list[StageCountRead]
    response_rate: float | None
    interview_rate: float | None
    offer_rate: float | None


class ChannelFunnelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    channel: Channel
    funnel: FunnelRead


class WeekCountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    week_start: date
    """The Monday the week starts on."""
    applications: int


class AnalyticsRead(BaseModel):
    """Analytics over every Application (Archived ones included) applied within the range."""

    model_config = ConfigDict(from_attributes=True)

    funnel: FunnelRead
    by_channel: list[ChannelFunnelRead]
    with_referral: FunnelRead
    without_referral: FunnelRead
    weekly: list[WeekCountRead]
    without_applied_date: int
    applied_from: date | None
    applied_to: date | None
