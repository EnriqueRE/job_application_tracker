"""The Alembic baseline builds the domain schema on an empty Postgres and tears it down."""

import os
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

# Register every table on Base.metadata: the domain models and the import mapping.
import tracker.domain
import tracker.import_jobtrack.mapping  # noqa: F401
from tracker.db import Base
from tracker.domain import guess_channel
from tracker.settings import get_settings

BACKEND_DIR = Path(__file__).resolve().parent.parent
DOMAIN_TABLES = {"organizations", "applications", "application_events"}


def _alembic_config() -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    return config


@pytest.fixture
def empty_database_url(engine: Engine, database_url: str) -> Iterator[str]:
    """A brand-new, unmigrated database in the shared container; DATABASE_URL points at it."""
    name = f"migration_{uuid4().hex}"
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    url = make_url(database_url).set(database=name).render_as_string(hide_password=False)
    os.environ["DATABASE_URL"] = url
    get_settings.cache_clear()
    try:
        yield url
    finally:
        os.environ["DATABASE_URL"] = database_url
        get_settings.cache_clear()
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))


def test_baseline_upgrades_an_empty_database_and_downgrades_cleanly(
    empty_database_url: str,
) -> None:
    config = _alembic_config()
    probe = create_engine(empty_database_url)
    try:
        command.upgrade(config, "head")
        assert set(inspect(probe).get_table_names()) >= DOMAIN_TABLES

        with probe.connect() as connection:
            drift = compare_metadata(MigrationContext.configure(connection), Base.metadata)
        assert drift == [], "models and the baseline migration disagree"

        command.downgrade(config, "base")
        assert DOMAIN_TABLES.isdisjoint(inspect(probe).get_table_names())
    finally:
        probe.dispose()


def test_next_action_migration_describes_date_only_next_actions_as_follow_up(
    empty_database_url: str,
) -> None:
    """JobTrack Next Actions were only a date; after 0003 every one also says what to do."""
    config = _alembic_config()
    probe = create_engine(empty_database_url)
    try:
        command.upgrade(config, "0002")
        with probe.begin() as connection:
            organization_id = connection.execute(
                text(
                    "INSERT INTO organizations (organization_type, name, normalized_name, "
                    "priority, created_at, updated_at) "
                    "VALUES ('company', 'Acme', 'acme', 3, now(), now()) RETURNING id"
                )
            ).scalar_one()
            for role, next_action_at in (("Dated", "2026-07-01"), ("Undated", None)):
                connection.execute(
                    text(
                        "INSERT INTO applications (organization_id, role, work_arrangement, "
                        "current_status, next_action_at, status_overridden, created_at, "
                        "updated_at) VALUES (:organization_id, :role, 'unspecified', "
                        "'applied', :next_action_at, false, now(), now())"
                    ),
                    {
                        "organization_id": organization_id,
                        "role": role,
                        "next_action_at": next_action_at,
                    },
                )

        command.upgrade(config, "head")

        with probe.connect() as connection:
            rows = connection.execute(
                text("SELECT role, next_action_description FROM applications ORDER BY role")
            ).all()
        assert [tuple(row) for row in rows] == [("Dated", "Follow up"), ("Undated", None)]
    finally:
        probe.dispose()


def test_contacts_migration_refuses_to_drop_recruiter_organizations(
    empty_database_url: str,
) -> None:
    """A recruiter Organization is a person; the upgrade stops rather than lose one."""
    config = _alembic_config()
    probe = create_engine(empty_database_url)
    try:
        command.upgrade(config, "0003")
        with probe.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO organizations (organization_type, name, normalized_name, "
                    "priority, created_at, updated_at) "
                    "VALUES ('recruiter', 'Jane Doe', 'jane doe', 3, now(), now())"
                )
            )

        with pytest.raises(RuntimeError, match="1 Organizations have type 'recruiter'"):
            command.upgrade(config, "head")

        with probe.connect() as connection:
            version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
        assert version == "0003"
    finally:
        probe.dispose()


CHANNEL_SAMPLES = [
    "Me postule en linkedin",
    "Yo me postule en LinkedIn",
    "Me contactaron por LinkedIn",
    "Me postule en LinkedIn para HashiCorp me llevó al sitio de careers de ibm",
    "Me postule en su sitio",
    "Aplique en su sitio",
    "Me postule en el sitio",
    "Site",
    "Me postule en greenhouse",
    "Me postule en workable",
    "Glassdoor",
    "Me contactaron porque encontraron mi contacto en la occ",
    "Me postule en job board",
    "Referido por hijo de ventura",
    "Websites",
    None,
]


def test_channel_migration_guesses_like_guess_channel_and_constrains_the_values(
    empty_database_url: str,
) -> None:
    """The SQL backfill and ``guess_channel`` (used by the importer) agree on real sources."""
    config = _alembic_config()
    probe = create_engine(empty_database_url)
    try:
        command.upgrade(config, "0004")
        with probe.begin() as connection:
            organization_id = connection.execute(
                text(
                    "INSERT INTO organizations (organization_type, name, normalized_name, "
                    "priority, created_at, updated_at) "
                    "VALUES ('company', 'Acme', 'acme', 3, now(), now()) RETURNING id"
                )
            ).scalar_one()
            for index, source in enumerate(CHANNEL_SAMPLES):
                connection.execute(
                    text(
                        "INSERT INTO applications (organization_id, role, work_arrangement, "
                        "vacancy_source, current_status, status_overridden, created_at, "
                        "updated_at) VALUES (:organization_id, :role, 'unspecified', "
                        ":source, 'applied', false, now(), now())"
                    ),
                    {"organization_id": organization_id, "role": str(index), "source": source},
                )

        command.upgrade(config, "head")

        with probe.connect() as connection:
            rows = connection.execute(
                text("SELECT vacancy_source, channel FROM applications ORDER BY role::int")
            ).all()
        assert [channel for _, channel in rows] == [
            guess_channel(source).value for source in CHANNEL_SAMPLES
        ]
        assert {source: channel for source, channel in rows}["Websites"] == "other"

        with pytest.raises(IntegrityError), probe.begin() as connection:
            connection.execute(text("UPDATE applications SET channel = 'referral'"))
    finally:
        probe.dispose()
