"""Analytics: the funnel, by Channel, by Referral, and weekly activity."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from tracker.api.schemas.analytics import AnalyticsRead
from tracker.db import get_session
from tracker.services import AnalyticsReport, AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.get("", response_model=AnalyticsRead)
def get_analytics(
    session: SessionDep,
    applied_from: Annotated[
        date | None, Query(description="Only Applications applied on or after this date")
    ] = None,
    applied_to: Annotated[
        date | None, Query(description="Only Applications applied on or before this date")
    ] = None,
) -> AnalyticsReport:
    """Computed from the live data on each request. Archived Applications are included."""
    return AnalyticsService(session).report(applied_from=applied_from, applied_to=applied_to)
