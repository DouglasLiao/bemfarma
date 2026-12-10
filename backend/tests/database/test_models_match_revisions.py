"""The SQLAlchemy models of the ported contexts match their Alembic revisions (ADR 0015).

A failure means a model changed without a revision: run `alembic revision --autogenerate`.
"""

from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import Engine

from config.constants import ALEMBIC_OWNED_BRANCHES
from config.model_registry import metadata
from config.schema_filters import include_name, include_object


def test_models_have_no_pending_schema_changes(database_engine: Engine) -> None:
    with database_engine.connect() as connection:
        context = MigrationContext.configure(
            connection,
            opts={
                'include_schemas': True,
                'include_name': include_name,
                'include_object': include_object,
                'compare_server_default': True,
                'target_metadata': metadata,
            },
        )
        differences = compare_metadata(context, metadata)

    assert differences == []
    assert {table.schema for table in metadata.tables.values()} == set(ALEMBIC_OWNED_BRANCHES)
