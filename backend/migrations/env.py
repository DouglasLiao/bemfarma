"""Alembic environment (ADR 0015): one database, one schema and one revision branch per context.

Run through `python -m config.migrate`: each context is an independent branch. Autogenerate must
target one branch (`alembic revision --autogenerate --head=<context>@head`) and compares only that
context's schema.
"""

from alembic import context
from sqlalchemy import Connection, MetaData

from bemfarma.platform.database import create_database_engine
from bemfarma.platform.logging import configure_logging
from config.constants import FRAMEWORK_LOGGERS
from config.environment import get_settings
from config.model_registry import metadata
from config.schema_filters import IncludeName, IncludeObject, branch_filters, include_name, include_object

target_metadata: MetaData = metadata


def autogenerate_branch() -> str | None:
    """The branch an `alembic revision --autogenerate --head=<branch>@head` run generates for.

    Returns None outside autogenerate (upgrade, downgrade, stamp, programmatic calls), which keep
    comparing every context schema.
    """
    cmd_opts = context.config.cmd_opts
    if not getattr(cmd_opts, 'autogenerate', False):
        return None
    head = getattr(cmd_opts, 'head', None)
    branch, separator, _ = head.partition('@') if isinstance(head, str) else ('', '', '')
    if not separator or not branch:
        raise RuntimeError(
            f'Autogenerate must target one context branch: pass --head=<context>@head (got {head!r}).'
        )
    return branch


def schema_filters() -> tuple[IncludeName, IncludeObject]:
    branch = autogenerate_branch()
    if branch is None:
        return include_name, include_object
    return branch_filters(branch)


def run_migrations(connection: Connection) -> None:
    branch_include_name, branch_include_object = schema_filters()
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_schemas=True,
        include_name=branch_include_name,
        include_object=branch_include_object,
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
