"""Alembic environment (ADR 0015): one database, one schema and one revision branch per context.

Run `alembic upgrade heads` (plural): each context is an independent branch.
"""

from alembic import context
from sqlalchemy import Connection, MetaData

from bemfarma.platform.database import create_database_engine
from bemfarma.platform.logging import configure_logging
from config.constants import FRAMEWORK_LOGGERS
from config.environment import get_settings
from config.model_registry import metadata
from config.schema_filters import include_name, include_object

target_metadata: MetaData = metadata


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
