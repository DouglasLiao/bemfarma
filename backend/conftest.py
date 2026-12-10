"""Shared pytest configuration for the backend."""

from collections.abc import Iterator

import pytest
from django.conf import settings
from django.core.cache import cache
from django.db import connection

from config.constants import ALEMBIC_OWNED_BRANCHES

pytest_plugins = ['tests.sqlalchemy_fixtures']

# Schemas that Django still migrates; the ported ones live in the SQLAlchemy test database.
MODULE_SCHEMAS = [
    context.rsplit('.', 1)[1]
    for context in settings.BEMFARMA_CONTEXTS
    if context.rsplit('.', 1)[1] not in ALEMBIC_OWNED_BRANCHES
]


def uses_transactional_db(request: pytest.FixtureRequest) -> bool:
    marker = request.node.get_closest_marker('django_db')
    marked_transactional = marker is not None and bool(marker.kwargs.get('transaction', False))
    return marked_transactional or 'transactional_db' in request.fixturenames


@pytest.fixture(autouse=True)
def clear_cache() -> Iterator[None]:
    """Throttle counters live in the cache; start every test with a fresh budget."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def truncate_module_schemas(request: pytest.FixtureRequest) -> Iterator[None]:
    """Empty context-owned schemas after transactional tests.

    Django's test flush only sees tables on the search path, so tables placed in a module's
    own PostgreSQL schema (ADR 0013) would otherwise leak between transactional tests.
    """
    if not uses_transactional_db(request):
        yield
        return
    request.getfixturevalue('transactional_db')
    yield
    quote = connection.ops.quote_name
    with connection.cursor() as cursor:
        cursor.execute(
            'SELECT schemaname, tablename FROM pg_tables WHERE schemaname = ANY(%s)', [MODULE_SCHEMAS]
        )
        tables = [f'{quote(schema)}.{quote(table)}' for schema, table in cursor.fetchall()]
        if tables:
            cursor.execute(f'TRUNCATE {", ".join(tables)} CASCADE')  # noqa: S608 - quoted catalog names
