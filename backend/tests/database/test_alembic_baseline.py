"""The Alembic baselines must recreate exactly the schema the Django migrations build (ADR 0015).

Compares the contexts that Django still migrates; a ported context was compared before its Django
migrations were removed. Removed together with the last Django migrations in the cleanup step.
"""

from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from django.db import connection as django_connection
from sqlalchemy import Engine, text

from bemfarma.platform.database import create_database_engine
from config.constants import ALEMBIC_OWNED_BRANCHES, MIGRATED_SCHEMAS
from config.environment import get_settings
from tests.constants import MAINTENANCE_DATABASE
from tests.database.constants import ALEMBIC_CONFIG_PATH, ALEMBIC_DATABASE_SUFFIX

SchemaDescription = dict[str, list[tuple[object, ...]]]

COLUMNS_QUERY = text(
    """
    SELECT table_schema, table_name, ordinal_position, column_name, data_type,
           character_maximum_length, is_nullable, column_default, is_identity, identity_generation
    FROM information_schema.columns
    WHERE table_schema = ANY(:schemas)
    ORDER BY table_schema, table_name, ordinal_position
    """
)
CONSTRAINTS_QUERY = text(
    """
    SELECT n.nspname, t.relname, c.conname, c.contype, pg_get_constraintdef(c.oid),
           c.condeferrable, c.condeferred
    FROM pg_constraint c
    JOIN pg_class t ON t.oid = c.conrelid
    JOIN pg_namespace n ON n.oid = t.relnamespace
    WHERE n.nspname = ANY(:schemas)
    ORDER BY n.nspname, t.relname, c.conname
    """
)
INDEXES_QUERY = text(
    """
    SELECT schemaname, tablename, indexname, indexdef
    FROM pg_indexes
    WHERE schemaname = ANY(:schemas)
    ORDER BY schemaname, tablename, indexname
    """
)


DJANGO_SCHEMAS = sorted(MIGRATED_SCHEMAS - set(ALEMBIC_OWNED_BRANCHES))


def describe(engine: Engine, schemas: list[str]) -> SchemaDescription:
    with engine.connect() as connection:
        return {
            name: [tuple(row) for row in connection.execute(query, {'schemas': schemas})]
            for name, query in (
                ('columns', COLUMNS_QUERY),
                ('constraints', CONSTRAINTS_QUERY),
                ('indexes', INDEXES_QUERY),
            )
        }


def alembic_config(database: str) -> Config:
    config = Config(ALEMBIC_CONFIG_PATH)
    config.attributes['database_url'] = get_settings().database_url_for(database)
    return config


@pytest.fixture
def django_database(db: None) -> str:
    """Name of the test database that pytest-django built with the Django migrations."""
    return str(django_connection.settings_dict['NAME'])


@pytest.fixture
def alembic_database(django_database: str) -> Iterator[str]:
    """A scratch database next to the Django test database, migrated only by Alembic."""
    name = f'{django_database}{ALEMBIC_DATABASE_SUFFIX}'
    maintenance = create_database_engine(
        get_settings().database_url_for(MAINTENANCE_DATABASE)
    ).execution_options(isolation_level='AUTOCOMMIT')
    try:
        with maintenance.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}"'))
            connection.execute(text(f'CREATE DATABASE "{name}"'))
        yield name
        with maintenance.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    finally:
        maintenance.dispose()


def test_alembic_baselines_match_the_django_schema(django_database: str, alembic_database: str) -> None:
    command.upgrade(alembic_config(alembic_database), 'heads')

    django_engine = create_database_engine(get_settings().database_url_for(django_database))
    alembic_engine = create_database_engine(get_settings().database_url_for(alembic_database))
    try:
        django_schema = describe(django_engine, DJANGO_SCHEMAS)
        assert django_schema['columns'], 'The Django test database has no context tables to compare.'
        assert describe(alembic_engine, DJANGO_SCHEMAS) == django_schema
    finally:
        django_engine.dispose()
        alembic_engine.dispose()


def test_alembic_baselines_downgrade_to_an_empty_database(alembic_database: str) -> None:
    config = alembic_config(alembic_database)
    command.upgrade(config, 'heads')
    command.downgrade(config, 'base')

    engine = create_database_engine(get_settings().database_url_for(alembic_database))
    try:
        assert describe(engine, sorted(MIGRATED_SCHEMAS)) == {'columns': [], 'constraints': [], 'indexes': []}
    finally:
        engine.dispose()
