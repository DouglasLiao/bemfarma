"""Constants of the application assembly."""

from bemfarma.modules.inventory.constants import PUBLISHED_EVENTS as INVENTORY_PUBLISHED_EVENTS

API_TITLE = 'BemFarma API'
API_PREFIX = '/api/v1'
OPENAPI_URL = '/api/openapi.json'
DOCS_URL = '/api/docs'
# Framework loggers routed through the JSON handler; uvicorn's access log is replaced by
# `http.request_completed` and stays disabled.
FRAMEWORK_LOGGERS = ('uvicorn', 'uvicorn.error', 'celery', 'alembic')

# Bounded contexts in their canonical order (ADR 0002); each mounts `api.routes.router`.
CONTEXT_PACKAGES = (
    'bemfarma.modules.accounts',
    'bemfarma.modules.catalog',
    'bemfarma.modules.inventory',
    'bemfarma.modules.pricing',
    'bemfarma.modules.ordering',
    'bemfarma.modules.prescriptions',
    'bemfarma.modules.payments',
    'bemfarma.modules.fulfillment',
    'bemfarma.modules.compliance',
    'bemfarma.modules.notifications',
)
# Platform packages with their own tables or tasks.
PLATFORM_PACKAGES = ('bemfarma.platform.messaging',)

# Alembic branches, one per schema with tables (ADR 0013); `migrate` upgrades them in this order.
ALEMBIC_BRANCHES = ('messaging', 'accounts', 'catalog', 'inventory', 'pricing')
MIGRATED_SCHEMAS = frozenset(ALEMBIC_BRANCHES)
ALEMBIC_CONFIG_FILE = 'alembic.ini'

# Celery: modules that declare tasks, the timezone of beat schedules, and the scheduled tasks.
CELERY_APP_NAME = 'bemfarma'
CELERY_TASK_MODULES = ('bemfarma.platform.messaging.tasks', 'bemfarma.modules.inventory.tasks')
TIME_ZONE = 'America/Sao_Paulo'
RELAY_OUTBOX_TASK = 'messaging.relay_outbox'
EXPIRE_RESERVATIONS_TASK = 'inventory.expire_reservations'

# Architecture explorer (/docs-diagram, ADR 0014).
DOCS_DIAGRAM_PREFIX = '/docs-diagram'
DOCS_DIAGRAM_DATA_FILE = 'generated/architecture.json'

# Event contracts whose topics (and dead-letter topics) `ensure-kafka-topics` creates; the broker
# does not auto-create topics.
MESSAGING_EVENT_CONTRACTS = [*INVENTORY_PUBLISHED_EVENTS]
