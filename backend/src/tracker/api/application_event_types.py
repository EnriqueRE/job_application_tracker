"""The Application Event types and how each one behaves, so clients don't hard-code it."""

from fastapi import APIRouter

from tracker.api.schemas.application_events import ApplicationEventTypeRead
from tracker.domain import ApplicationEventType, default_next_action_choice, status_for_event

router = APIRouter(prefix="/application-event-types", tags=["application-events"])


@router.get("", response_model=list[ApplicationEventTypeRead])
def list_application_event_types() -> list[ApplicationEventTypeRead]:
    """Every Application Event type with the Pipeline Status it sets (null when it leaves
    the status unchanged) and the Next Action choice logging it starts on."""
    return [
        ApplicationEventTypeRead(
            event_type=event_type,
            resulting_status=status_for_event(event_type),
            next_action_default=default_next_action_choice(event_type),
        )
        for event_type in ApplicationEventType
    ]
