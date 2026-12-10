"""Pytest fixtures for code that runs on SQLAlchemy (ADR 0015).

The ported contexts get their own test database, built with `config.migrate` exactly as a
deployment would build it. Each test receives a session joined to an outer transaction that is
rolled back afterwards; commands that open `atomic(session)` work on savepoints inside it.
Concurrency tests use `committed_sessions` instead: real, independent connections whose effects
are committed and truncated after the test.
"""

from collections.abc import Iterator

import pytest
from sqlalchemy import URL, Engine, text
from sqlalchemy.orm import Session

from bemfarma.platform.database import (
    SessionFactory,
    configure_session_factory,
    create_database_engine,
    create_session_factory,
)
from config.constants import ALEMBIC_OWNED_BRANCHES
from config.environment import get_settings
from config.migrate import migrate
from tests.constants import MAINTENANCE_DATABASE, SQLALCHEMY_TEST_DATABASE_PREFIX


def _recreate_database(name: str) -> None:
    maintenance = create_database_engine(get_settings().database_url_for(MAINTENANCE_DATABASE))
    try:
        with maintenance.execution_options(isolation_level='AUTOCOMMIT').connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
            connection.execute(text(f'CREATE DATABASE "{name}"'))
    finally:
        maintenance.dispose()


def _drop_database(name: str) -> None:
    maintenance = create_database_engine(get_settings().database_url_for(MAINTENANCE_DATABASE))
    try:
        with maintenance.execution_options(isolation_level='AUTOCOMMIT').connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    finally:
        maintenance.dispose()


@pytest.fixture(scope='session')
def sqlalchemy_database_url() -> Iterator[URL]:
    name = f'{SQLALCHEMY_TEST_DATABASE_PREFIX}{get_settings().postgres_db}'
    _recreate_database(name)
    url = get_settings().database_url_for(name)
    migrate(url)
    yield url
    _drop_database(name)


@pytest.fixture(scope='session')
def database_engine(sqlalchemy_database_url: URL) -> Iterator[Engine]:
    engine = create_database_engine(sqlalchemy_database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def session(database_engine: Engine) -> Iterator[Session]:
    """A session whose every commit stays inside one rolled-back outer transaction."""
    with database_engine.connect() as connection:
        outer = connection.begin()
        test_session = Session(
            bind=connection,
            join_transaction_mode='create_savepoint',
            expire_on_commit=False,
            autobegin=False,
        )
        try:
            yield test_session
        finally:
            test_session.close()
            outer.rollback()


@pytest.fixture
def committed_sessions(database_engine: Engine) -> Iterator[SessionFactory]:
    """Independent sessions that really commit; the ported schemas are truncated afterwards."""
    factory = create_session_factory(database_engine)
    configure_session_factory(factory)
    yield factory
    with database_engine.begin() as connection:
        tables = connection.execute(
            text('SELECT schemaname, tablename FROM pg_tables WHERE schemaname = ANY(:schemas)'),
            {'schemas': list(ALEMBIC_OWNED_BRANCHES)},
        ).all()
        if tables:
            names = ', '.join(f'"{schema}"."{table}"' for schema, table in tables)
            connection.execute(text(f'TRUNCATE {names} CASCADE'))
