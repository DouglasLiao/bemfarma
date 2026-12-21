"""`config.migrate` builds the ported schemas and adopts ones that Django created (ADR 0015)."""

from collections.abc import Iterator

import pytest
from alembic import command
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import URL, text

from bemfarma.platform.database import create_database_engine
from config.environment import get_settings
from config.migrate import alembic_config, baseline_revision, migrate
from tests.constants import MAINTENANCE_DATABASE
from tests.database.constants import ADOPTION_DATABASE, DJANGO_ERA_BRANCHES


@pytest.fixture
def scratch_database() -> Iterator[URL]:
    maintenance = create_database_engine(get_settings().database_url_for(MAINTENANCE_DATABASE))
    autocommit = maintenance.execution_options(isolation_level='AUTOCOMMIT')
    try:
        with autocommit.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{ADOPTION_DATABASE}" WITH (FORCE)'))
            connection.execute(text(f'CREATE DATABASE "{ADOPTION_DATABASE}"'))
        yield get_settings().database_url_for(ADOPTION_DATABASE)
        with autocommit.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{ADOPTION_DATABASE}" WITH (FORCE)'))
    finally:
        maintenance.dispose()


def current_heads(url: URL) -> set[str]:
    engine = create_database_engine(url)
    try:
        with engine.connect() as connection:
            return set(MigrationContext.configure(connection).get_current_heads())
    finally:
        engine.dispose()


def test_a_schema_built_before_the_port_is_adopted_without_recreating_tables(scratch_database: URL) -> None:
    config = alembic_config(scratch_database)
    script = ScriptDirectory.from_config(config)
    expected_heads = set(script.get_heads())
    # The Django-era schema equals each legacy context's baseline revision; later revisions and
    # contexts are applied by `migrate` after adoption.
    for branch in DJANGO_ERA_BRANCHES:
        command.upgrade(config, baseline_revision(script, branch))
    engine = create_database_engine(scratch_database)
    try:
        with engine.begin() as connection:
            connection.execute(text('DROP TABLE alembic_version'))
    finally:
        engine.dispose()

    migrate(scratch_database)

    assert current_heads(scratch_database) == expected_heads
    migrate(scratch_database)
    assert current_heads(scratch_database) == expected_heads
