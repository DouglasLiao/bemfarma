"""Alembic environment (ADR 0015): one database, one schema and one revision branch per context.

Run `alembic upgrade heads` (plural): each context is an independent branch.
"""

from collections.abc import MutableMapping
from typing import Literal

from alembic import context
from sqlalchemy import Connection, MetaData
from sqlalchemy.schema import SchemaItem

from bemfarma.platform.database import create_database_engine
from bemfarma.platform.logging import configure_logging
from bemfarma.platform.persistence import Base
from config.constants import FRAMEWORK_LOGGERS, MIGRATED_SCHEMAS
from config.environment import get_settings

target_metadata: MetaData = Base.metadata


NameKind = Literal[
    'schema', 'table', 'column', 'index', 'unique_constraint', 'foreign_key_constraint', 'check_constraint'
]
ParentNames = MutableMapping[Literal['schema_name', 'table_name', 'schema_qualified_table_name'], str | None]


def include_name(name: str | None, type_: NameKind, parent_names: ParentNames) -> bool:
    """Compare only the context schemas; framework tables (Django's, until cleanup) are ignored."""
    if type_ == 'schema':
        return name in MIGRATED_SCHEMAS
    return True


def include_object(
    item: SchemaItem, name: str | None, type_: str, reflected: bool, compare_to: SchemaItem | None
) -> bool:
    schema = getattr(item, 'schema', None)
    return type_ != 'table' or schema in MIGRATED_SCHEMAS


def run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_schemas=True,
        include_name=include_name,
        include_object=include_object,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, FRAMEWORK_LOGGERS)
    url = context.config.attributes.get('database_url', settings.database_url)
    engine = create_database_engine(url)
    try:
        with engine.connect() as connection:
            run_migrations(connection)
    finally:
        engine.dispose()


if context.is_offline_mode():
    raise RuntimeError('Offline (SQL script) migrations are not supported; run against a database.')
run_migrations_online()
