"""Furthest Stage: how far an Application got, from its events, status and applied date."""

import pytest

from tracker.domain import ApplicationStatus as S
from tracker.domain import furthest_stage


@pytest.mark.parametrize(
    ("statuses", "applied", "expected"),
    [
        ([S.APPLIED, S.INTERVIEW, S.REJECTED], False, S.INTERVIEW),
        ([S.APPLIED, S.FINAL_INTERVIEW], False, S.FINAL_INTERVIEW),
        ([S.SAVED], False, None),
        ([S.APPLIED, S.NO_RESPONSE], False, S.APPLIED),
        ([S.REJECTED], True, S.APPLIED),
        ([S.SAVED, None, S.WITHDRAWN], False, None),
        ([S.OFFER, S.APPLIED], False, S.OFFER),
    ],
    ids=[
        "rejected after an interview → interview",
        "Status Override of final interview over an applied event → final interview",
        "saved with no events → none",
        "applied then no response → applied",
        "rejected with an applied date and no applied event → applied",
        "outcomes and saved only → none",
        "order of events does not matter → offer",
    ],
)
def test_furthest_stage(statuses: list[S | None], applied: bool, expected: S | None) -> None:
    assert furthest_stage(statuses, applied=applied) == expected
