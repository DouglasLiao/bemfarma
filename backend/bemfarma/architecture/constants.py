"""Vocabulary and fixed parameters of the architecture graph (schema 1.0)."""

import re
from enum import StrEnum

SCHEMA_VERSION = '1.0'
PROJECT_NAME = 'BemFarma'

# Repository layout, relative to the repository root.
BACKEND_DIR = 'backend'
FRONTEND_DIR = 'frontend'
FRONTEND_APP_DIR = 'frontend/src/app'
FRONTEND_FEATURES_DIR = 'frontend/src/features'
COMPOSE_FILE = 'compose.yaml'
REGENERATE_HINT = 'Run `make docs-diagram` and commit the result.'
REQUIRED_REPOSITORY_ENTRIES = (COMPOSE_FILE, FRONTEND_APP_DIR, BACKEND_DIR)

# Python package layout, relative to the backend directory.
SHARED_PACKAGE = 'bemfarma.shared'
PLATFORM_PACKAGE = 'bemfarma.platform'
MODULES_PACKAGE = 'bemfarma.modules'
CELERY_APP_MODULE = 'config.celery'
CONTEXT_SKIPPED_DIRS = frozenset({'tests', 'migrations', '__pycache__'})
COMMANDS_FILE = 'commands.py'
QUERIES_FILE = 'queries.py'
POLICIES_FILE = 'policies.py'
PLATFORM_SKIPPED_MODULES = frozenset({'apps', 'constants', 'exceptions', 'models', 'ports', 'tasks'})
EVENT_CONTRACTS_SETTING = 'MESSAGING_EVENT_CONTRACTS'
SERVICES_FILE = 'services.py'
TASKS_FILE = 'tasks.py'
VIEWS_FILE = 'api/views.py'

# Frontend scanning.
FRONTEND_PAGE_FILE = 'page.tsx'
FRONTEND_SOURCE_SUFFIXES = ('.ts', '.tsx')
FRONTEND_PLACEHOLDER_FILES = frozenset({'.gitkeep'})
FRONTEND_FEATURE_IMPORT_PATTERN = re.compile(r"from\s+'@/features/([a-z0-9-]+)(?:/[^']*)?'")
FRONTEND_PATH_LITERAL_PATTERN = re.compile(r"'(/[A-Za-z0-9_./-]+)'")

# HTTP.
HTTP_METHODS = ('GET', 'POST', 'PUT', 'PATCH', 'DELETE')
ANY_METHOD = 'ANY'
SUCCESS_RESPONSE_HELPER = 'success_response'
ERROR_RESPONSE_HELPER = 'error_response'
PUBLIC_PERMISSION = 'AllowAny'
ADMIN_APP_NAME = 'admin'
QUERY_PARAMS_ATTRIBUTE = 'query_params'
SERIALIZER_SUFFIX = 'Serializer'
SERIALIZER_FIELD_SUFFIX = 'Field'
ERROR_CODE_ATTRIBUTE = 'code'
PLATFORM_CODES_MODULE = 'bemfarma.platform.http.codes'
PATH_PARAMETER_PATTERN = re.compile(r'<(?:(?P<converter>[a-z_]+):)?(?P<name>[A-Za-z_][A-Za-z0-9_]*)>')

# Models.
SOFT_LINK_MARKER = 'soft link'
SCHEMA_TABLE_SEPARATOR = '"."'

# Celery.
SHARED_TASK_DECORATOR = 'shared_task'
AUTODISCOVER_CALL = 'autodiscover_tasks'
CELERY_COMMAND = 'celery'
CELERY_WORKER_COMMAND = 'worker'
CELERY_BEAT_COMMAND = 'beat'

# Stack detection: dependency name -> display name.
PYTHON_FRAMEWORKS = {
    'django': 'Django',
    'djangorestframework': 'Django REST framework',
    'celery': 'Celery',
    'confluent-kafka': 'confluent-kafka',
}
JAVASCRIPT_FRAMEWORKS = {'next': 'Next.js', 'react': 'React', '@xyflow/react': 'React Flow'}
BACKEND_PYPROJECT = 'pyproject.toml'
FRONTEND_PACKAGE_JSON = 'frontend/package.json'
PLATFORM_APPS_PREFIX = 'bemfarma.platform.'
DEPENDENCY_NAME_PATTERN = re.compile(r'^([A-Za-z0-9_.-]+)(?:\[[^\]]*\])?\s*(.*)$')

# Libraries whose import proves that code talks to a piece of infrastructure.
KAFKA_CLIENT_PACKAGES = ('confluent_kafka', 'kafka', 'aiokafka')
KAFKA_IMAGE_PREFIX = 'apache/kafka'
POSTGRES_IMAGE_PREFIX = 'postgres'
REDIS_IMAGE_PREFIX = 'redis'
POSTGRES_ENGINE = 'django.db.backends.postgresql'

# Layout: a column per node type, rows ordered by group and label.
LAYOUT_COLUMN_UNKNOWN = 10


class Layer(StrEnum):
    FRONTEND = 'frontend'
    API = 'api'
    APPLICATION = 'application'
    DOMAIN = 'domain'
    DATA = 'data'
    INFRASTRUCTURE = 'infrastructure'
    EXTERNAL = 'external'


class NodeType(StrEnum):
    PAGE = 'page'
    MODULE = 'module'
    ENDPOINT = 'endpoint'
    HANDLER = 'handler'
    SERVICE = 'service'
    USE_CASE = 'use_case'
    POLICY = 'policy'
    MODEL = 'model'
    TASK = 'task'
    SCHEDULED_JOB = 'scheduled_job'
    DATABASE = 'database'
    QUEUE = 'queue'
    CONTAINER = 'container'
    EVENT = 'event'


class EdgeType(StrEnum):
    IMPORTS = 'imports'
    CALLS = 'calls'
    EXPOSES = 'exposes'
    ROUTES_TO = 'routes_to'
    READS = 'reads'
    WRITES = 'writes'
    RELATES_TO = 'relates_to'
    REFERENCES = 'references'
    STORED_IN = 'stored_in'
    TRIGGERS = 'triggers'
    EXECUTES = 'executes'
    PUBLISHES = 'publishes'
    CONSUMES = 'consumes'
    DEPENDS_ON = 'depends_on'
    CONNECTS_TO = 'connects_to'
    USES = 'uses'


class Confidence(StrEnum):
    VERIFIED = 'verified'
    INFERRED = 'inferred'
    UNKNOWN = 'unknown'


class GroupKind(StrEnum):
    FRONTEND = 'frontend'
    BOUNDED_CONTEXT = 'bounded_context'
    SHARED_KERNEL = 'shared_kernel'
    PLATFORM = 'platform'
    PROJECT = 'project'
    INFRASTRUCTURE = 'infrastructure'


class ImplementationStatus(StrEnum):
    IMPLEMENTED = 'implemented'
    SCAFFOLD = 'scaffold'
    CONFIGURED_UNUSED = 'configured_unused'
    IN_USE = 'in_use'


class UseCaseKind(StrEnum):
    COMMAND = 'command'
    QUERY = 'query'


LAYER_ORDER: tuple[Layer, ...] = tuple(Layer)

LAYER_BY_NODE_TYPE: dict[NodeType, Layer] = {
    NodeType.PAGE: Layer.FRONTEND,
    NodeType.ENDPOINT: Layer.API,
    NodeType.HANDLER: Layer.API,
    NodeType.SERVICE: Layer.APPLICATION,
    NodeType.USE_CASE: Layer.APPLICATION,
    NodeType.TASK: Layer.APPLICATION,
    NodeType.SCHEDULED_JOB: Layer.APPLICATION,
    NodeType.POLICY: Layer.DOMAIN,
    NodeType.EVENT: Layer.DOMAIN,
    NodeType.MODEL: Layer.DATA,
    NodeType.DATABASE: Layer.DATA,
    NodeType.QUEUE: Layer.INFRASTRUCTURE,
    NodeType.CONTAINER: Layer.INFRASTRUCTURE,
}

LAYOUT_COLUMN_BY_NODE_TYPE: dict[NodeType, int] = {
    NodeType.PAGE: 0,
    NodeType.ENDPOINT: 1,
    NodeType.SCHEDULED_JOB: 1,
    NodeType.HANDLER: 2,
    NodeType.TASK: 2,
    NodeType.SERVICE: 3,
    NodeType.USE_CASE: 4,
    NodeType.POLICY: 5,
    NodeType.MODEL: 6,
    NodeType.EVENT: 6,
    NodeType.DATABASE: 7,
    NodeType.QUEUE: 7,
    NodeType.CONTAINER: 8,
    NodeType.MODULE: 9,
}
FRONTEND_MODULE_COLUMN = 0

# Group identifiers that are not bounded contexts.
FRONTEND_GROUP = 'frontend'
SHARED_GROUP = 'shared'
PLATFORM_GROUP = 'platform'
PROJECT_GROUP = 'project'
INFRASTRUCTURE_GROUP = 'infrastructure'

# Validation: patterns that must never appear in the published graph.
SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----'),
    re.compile(r'[a-z][a-z0-9+.-]*://[^/\s:@"]+:[^/\s@"]+@'),
    re.compile(r'AKIA[0-9A-Z]{16}'),
    re.compile(r'(?i)(password|passwd|secret_key|api_key|token)\s*[=:]\s*[^\s",]{4,}'),
)
MINIMUM_SECRET_LENGTH = 6
SECRET_SETTING_NAMES = (
    'SECRET_KEY',
    'JWT_SIGNING_KEY',
    'CELERY_BROKER_URL',
    'REDIS_URL',
    'KAFKA_BOOTSTRAP_SERVERS',
)
SECRET_DATABASE_KEYS = ('PASSWORD',)
SECRET_CACHE_KEYS = ('LOCATION',)

LIMITATIONS: tuple[str, ...] = (
    'Discovery is static: Python sources are parsed with ast, and Django registries (URLs, models, '
    'settings) are read without executing requests, tasks, or database queries.',
    'Calls are resolved through module-level imports. A method called on a local object is followed '
    'only when a traced function constructs its class (dependency providers); such edges are marked '
    'inferred. getattr, callbacks, and Celery .delay()/.apply_async() calls are not traced.',
    'Write versus read access of commands is inferred from the CQRS convention (commands.py writes, '
    'queries.py reads); individual ORM operations are not classified.',
    'Soft links between contexts are inferred from the field help_text; they have no foreign key.',
    'Frontend-to-backend calls are detected only from string literals in feature api/ files.',
    'Infrastructure links between Django settings and Compose services are inferred from engines, '
    'URL schemes, and image names; environment values are never read.',
    'Request and response schemas come from DRF serializer declarations; there is no OpenAPI document.',
)

MANY_TO_ONE = 'many-to-one'
DEFAULT_DATABASE_ALIAS = 'default'
