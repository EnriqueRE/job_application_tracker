"""Domain services: the use-case interface the API and importer build on.

Every service wraps a SQLAlchemy ``Session``; methods ``flush`` but never commit,
so the caller owns the transaction.
"""

from tracker.services.analytics import AnalyticsReport, AnalyticsService
from tracker.services.applications import ApplicationService, ApplicationSort, SortOrder
from tracker.services.contacts import ContactService
from tracker.services.errors import (
    ConflictError,
    DomainError,
    DuplicateInvolvementError,
    DuplicateOrganizationError,
    InvalidValueError,
    NotFoundError,
    OrganizationArchivedError,
    OrganizationInUseError,
)
from tracker.services.organizations import OrganizationService, normalize_name

__all__ = [
    "AnalyticsReport",
    "AnalyticsService",
    "ApplicationService",
    "ApplicationSort",
    "ConflictError",
    "ContactService",
    "DomainError",
    "DuplicateInvolvementError",
    "DuplicateOrganizationError",
    "InvalidValueError",
    "NotFoundError",
    "OrganizationArchivedError",
    "OrganizationInUseError",
    "OrganizationService",
    "SortOrder",
    "normalize_name",
]
