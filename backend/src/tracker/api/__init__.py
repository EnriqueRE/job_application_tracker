from fastapi import APIRouter

from tracker.api import (
    analytics,
    application_event_types,
    application_events,
    applications,
    contacts,
    health,
    organizations,
)

router = APIRouter(prefix="/api")
router.include_router(health.router)
router.include_router(organizations.router)
router.include_router(applications.router)
router.include_router(application_events.router)
router.include_router(application_event_types.router)
router.include_router(contacts.router)
router.include_router(analytics.router)
