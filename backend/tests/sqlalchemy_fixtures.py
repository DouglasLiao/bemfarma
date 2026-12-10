"""Pytest fixtures for the database and the FastAPI application (ADR 0015).

Tests get their own database, built with `config.migrate` exactly as a deployment would build
it. Each test receives a session joined to an outer transaction that is rolled back afterwards;
commands that open `atomic(session)` work on savepoints inside it.
Concurrency tests use `committed_sessions` instead: real, independent connections whose effects
are committed and truncated after the test.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Protocol

import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlalchemy import URL, Engine, text
from sqlalchemy.orm import Session

from bemfarma.platform.auth.tokens import TokenSettings
from bemfarma.platform.database import (
    SessionFactory,
    configure_session_factory,
    create_database_engine,
    create_session_factory,
)
from bemfarma.platform.http.dependencies import get_session
from config.app import create_app
from config.constants import ALEMBIC_BRANCHES
from config.environment import Settings, get_settings
from config.migrate import migrate
from tests.constants import MAINTENANCE_DATABASE, TEST_DATABASE_PREFIX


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
    name = f'{TEST_DATABASE_PREFIX}{get_settings().postgres_db}'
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
    """Independent sessions that really commit; the context schemas are truncated afterwards."""
    factory = create_session_factory(database_engine)
    configure_session_factory(factory)
    yield factory
    with database_engine.begin() as connection:
        tables = connection.execute(
            text('SELECT schemaname, tablename FROM pg_tables WHERE schemaname = ANY(:schemas)'),
            {'schemas': list(ALEMBIC_BRANCHES)},
        ).all()
        if tables:
            names = ', '.join(f'"{schema}"."{table}"' for schema, table in tables)
            connection.execute(text(f'TRUNCATE {names} CASCADE'))


class ClientFactory(Protocol):
    """Builds a TestClient of the application; keyword arguments override settings fields."""

    def __call__(self, **overrides: str | int | bool | Path) -> TestClient: ...


@pytest.fixture
def api_settings(sqlalchemy_database_url: URL) -> Settings:
    """Settings pointing at the test database."""
    return get_settings().model_copy(update={'postgres_db': sqlalchemy_database_url.database})


@pytest.fixture
def clean_rate_limits(api_settings: Settings) -> Iterator[None]:
    """Rate-limit counters live in Redis; start every API test with a fresh budget."""
    redis = Redis.from_url(api_settings.redis_cache_url)
    try:
        redis.flushdb()
        yield
        redis.flushdb()
    finally:
        redis.close()


@pytest.fixture
def api_client_factory(
    api_settings: Settings, session: Session, clean_rate_limits: None
) -> Iterator[ClientFactory]:
    """Build clients whose requests share the test's rolled-back session; overrides change settings."""
    clients: list[TestClient] = []

    def build(**overrides: str | int | bool | Path) -> TestClient:
        app = create_app(api_settings.model_copy(update=overrides))
        app.dependency_overrides[get_session] = lambda: session
        client = TestClient(app)
        client.__enter__()
        clients.append(client)
        return client

    yield build
    for client in clients:
        client.__exit__(None, None, None)


@pytest.fixture
def api_client(api_client_factory: ClientFactory) -> TestClient:
    return api_client_factory()


@pytest.fixture(scope='session')
def kafka_bootstrap_servers() -> str:
    """Broker of the Compose environment, for tests marked `kafka`."""
    return get_settings().kafka_bootstrap_servers


@pytest.fixture
def token_settings(api_settings: Settings) -> TokenSettings:
    """Signing key and lifetimes of the tokens the test application issues."""
    return api_settings.token_settings
