"""Constants of the application assembly."""

API_TITLE = 'BemFarma API'
API_PREFIX = '/api/v1'
OPENAPI_URL = '/api/openapi.json'
DOCS_URL = '/api/docs'
# Framework loggers routed through the JSON handler; uvicorn's access log is replaced by
# `http.request_completed` and stays disabled.
FRAMEWORK_LOGGERS = ('uvicorn', 'uvicorn.error', 'celery', 'alembic')

# PostgreSQL schemas whose tables Alembic manages; one per context that has tables (ADR 0013).
MIGRATED_SCHEMAS = frozenset({'messaging', 'accounts', 'catalog', 'inventory'})
