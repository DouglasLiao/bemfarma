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
PLATFORM_SKIPPED_MODULES = frozenset({'constants', 'exceptions', 'models', 'ports', 'tasks'})
EVENT_CONTRACTS_SETTING = 'MESSAGING_EVENT_CONTRACTS'
SERVICES_FILE = 'services.py'
TASKS_FILE = 'tasks.py'
ROUTES_FILE = 'api/routes.py'

# Frontend scanning.
FRONTEND_PAGE_FILE = 'page.tsx'
FRONTEND_SOURCE_SUFFIXES = ('.ts', '.tsx')
FRONTEND_PLACEHOLDER_FILES = frozenset({'.gitkeep'})
FRONTEND_FEATURE_IMPORT_PATTERN = re.compile(r"from\s+'@/features/([a-z0-9-]+)(?:/[^']*)?'")
FRONTEND_PATH_LITERAL_PATTERN = re.compile(r"'(/[A-Za-z0-9_./-]+)'")

# HTTP.
SCHEMA_SUFFIX = 'Schema'
SUCCESS_PREFIX = 'success.'
ERROR_PREFIX = 'error.'
ERROR_CODE_ATTRIBUTE = 'code'
PLATFORM_CODES_MODULE = 'bemfarma.platform.http.codes'
VALIDATION_ERROR_CODE = 'VALIDATION_FAILED'
APPLICATION_PACKAGES = ('bemfarma.', 'config.')
# Dependencies whose presence on a route means a bearer token is required or the route is limited.
ACCESS_TOKEN_DEPENDENCY = 'bemfarma.platform.auth.dependencies.access_claims'  # noqa: S105 - a name
RATE_LIMIT_DEPENDENCY = 'bemfarma.platform.http.rate_limit.rate_limited.<locals>.check'
PATH_PARAMETER_PATTERN = re.compile(r'{(?P<name>[A-Za-z_][A-Za-z0-9_]*)(?::(?P<converter>[a-z_]+))?}')

# Models.
SOFT_LINK_MARKER = 'soft link'
SCHEMA_TABLE_SEPARATOR = '"."'

# Celery.
SHARED_TASK_DECORATOR = 'shared_task'
TASK_INCLUDE_KEYWORD = 'include'
CELERY_COMMAND = 'celery'
CELERY_WORKER_COMMAND = 'worker'
CELERY_BEAT_COMMAND = 'beat'

# Stack detection: dependency name -> display name.
PYTHON_FRAMEWORKS = {
    'fastapi': 'FastAPI',
    'sqlalchemy': 'SQLAlchemy',
    'alembic': 'Alembic',
    'celery': 'Celery',
    'confluent-kafka': 'confluent-kafka',
}
JAVASCRIPT_FRAMEWORKS = {'next': 'Next.js', 'react': 'React', '@xyflow/react': 'React Flow'}
BACKEND_PYPROJECT = 'pyproject.toml'
FRONTEND_PACKAGE_JSON = 'frontend/package.json'
DEPENDENCY_NAME_PATTERN = re.compile(r'^([A-Za-z0-9_.-]+)(?:\[[^\]]*\])?\s*(.*)$')

# Libraries whose import proves that code talks to a piece of infrastructure.
KAFKA_CLIENT_PACKAGES = ('confluent_kafka', 'kafka', 'aiokafka')
KAFKA_IMAGE_PREFIX = 'apache/kafka'
POSTGRES_IMAGE_PREFIX = 'postgres'
REDIS_IMAGE_PREFIX = 'redis'
# URL scheme of Celery's Redis transport; the broker URL itself is an environment value.
REDIS_BROKER_SCHEME = 'redis'
POSTGRES_DRIVER_PREFIX = 'postgresql'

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
# Settings fields whose values must never be published.
SECRET_SETTING_NAMES = (
    'jwt_signing_key',
    'postgres_password',
    'redis_url',
    'redis_cache_url',
    'kafka_bootstrap_servers',
)

LIMITATIONS: tuple[str, ...] = (
    'Discovery is static: Python sources are parsed with ast, and the FastAPI routes, SQLAlchemy '
    'models, and settings are read without executing requests, tasks, or database queries.',
    'Calls are resolved through module-level imports. A method called on a local object is followed '
    'only when a traced function constructs its class (dependency providers); such edges are marked '
    'inferred. getattr, callbacks, and Celery .delay()/.apply_async() calls are not traced.',
    'Write versus read access of commands is inferred from the CQRS convention (commands.py writes, '
    'queries.py reads); individual ORM operations are not classified.',
    'Soft links between contexts are inferred from the column doc; they have no foreign key.',
    'Frontend-to-backend calls are detected only from string literals in feature api/ files.',
    'Infrastructure links between settings and Compose services are inferred from the database '
    'driver, URL schemes, and image names; environment values are never read.',
    'Request and response schemas come from the Pydantic models a route declares or builds; error '
    'codes come from constants and domain exceptions referenced by the route and its dependencies.',
)

MANY_TO_ONE = 'many-to-one'
DEFAULT_DATABASE_ALIAS = 'default'

# Graph keys served by /docs-diagram/metadata (everything but nodes and edges).
METADATA_KEYS = (
    'schemaVersion',
    'project',
    'layers',
    'nodeTypes',
    'edgeTypes',
    'groups',
    'stats',
    'limitations',
)
