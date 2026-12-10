"""Django settings. Every value comes from the environment and is validated at startup."""

import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from bemfarma.architecture.access_modes import (
    DocsDiagramAccess,
    UnsupportedDocsDiagramAccessError,
    parse_docs_diagram_access,
)
from bemfarma.modules.inventory.constants import PUBLISHED_EVENTS as INVENTORY_PUBLISHED_EVENTS
from bemfarma.platform.auth.constants import MIN_SIGNING_KEY_LENGTH
from bemfarma.shared.feature_flags import (
    TransitionsBackend,
    UnsupportedTransitionsBackendError,
    parse_transitions_backend,
)

BASE_DIR = Path(__file__).resolve().parent.parent


def require_env(name: str) -> str:
    value = os.environ.get(name, '').strip()
    if not value:
        raise ImproperlyConfigured(f'Environment variable {name} is required. See .env.example.')
    return value


def env_flag(name: str, default: bool) -> bool:
    raw_value = os.environ.get(name)
    if raw_value is None:
        return default
    normalized = raw_value.strip().lower()
    if normalized in {'1', 'true', 'yes'}:
        return True
    if normalized in {'0', 'false', 'no'}:
        return False
    raise ImproperlyConfigured(f'Environment variable {name} must be a boolean, got {raw_value!r}.')


def env_positive_int(name: str, default: int) -> int:
    raw_value = os.environ.get(name)
    if raw_value is None or not raw_value.strip():
        return default
    try:
        value = int(raw_value)
    except ValueError as error:
        raise ImproperlyConfigured(
            f'Environment variable {name} must be an integer, got {raw_value!r}.'
        ) from error
    if value <= 0:
        raise ImproperlyConfigured(f'Environment variable {name} must be positive, got {value}.')
    return value


def env_list(name: str) -> list[str]:
    return [item.strip() for item in os.environ.get(name, '').split(',') if item.strip()]


LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO').strip().upper()
if LOG_LEVEL not in {'DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'}:
    raise ImproperlyConfigured(f'LOG_LEVEL must be a standard logging level, got {LOG_LEVEL!r}.')

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'json': {'()': 'bemfarma.platform.logging.JsonFormatter'},
    },
    'handlers': {
        'console': {'class': 'logging.StreamHandler', 'formatter': 'json'},
    },
    'root': {'handlers': ['console'], 'level': LOG_LEVEL},
    'loggers': {
        'django': {'handlers': ['console'], 'level': LOG_LEVEL, 'propagate': False},
        'bemfarma': {'handlers': ['console'], 'level': LOG_LEVEL, 'propagate': False},
    },
}

SECRET_KEY = require_env('DJANGO_SECRET_KEY')
DEBUG = env_flag('DJANGO_DEBUG', default=False)
ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS')

try:
    TRANSITIONS_BACKEND: TransitionsBackend = parse_transitions_backend(
        os.environ.get('TRANSITIONS_BACKEND', TransitionsBackend.PYTHON.value)
    )
except UnsupportedTransitionsBackendError as error:
    raise ImproperlyConfigured(str(error)) from error

BEMFARMA_CONTEXTS = [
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
]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'bemfarma.platform.messaging',
    *BEMFARMA_CONTEXTS,
    'bemfarma.architecture',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'HOST': require_env('POSTGRES_HOST'),
        'PORT': os.environ.get('POSTGRES_PORT', '5432'),
        'NAME': require_env('POSTGRES_DB'),
        'USER': require_env('POSTGRES_USER'),
        'PASSWORD': require_env('POSTGRES_PASSWORD'),
        'ATOMIC_REQUESTS': False,
    },
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

AUTH_USER_MODEL = 'accounts.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 10}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'America/Sao_Paulo'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'

# JWT (ADR 0011): short-lived stateless access tokens; refresh tokens rotate and are revocable.
JWT_SIGNING_KEY = require_env('JWT_SIGNING_KEY')
if len(JWT_SIGNING_KEY) < MIN_SIGNING_KEY_LENGTH:
    raise ImproperlyConfigured(f'JWT_SIGNING_KEY must have at least {MIN_SIGNING_KEY_LENGTH} characters.')
JWT_ACCESS_TOKEN_TTL = timedelta(seconds=env_positive_int('JWT_ACCESS_TOKEN_TTL_SECONDS', 300))
JWT_REFRESH_TOKEN_TTL = timedelta(seconds=env_positive_int('JWT_REFRESH_TOKEN_TTL_SECONDS', 7 * 24 * 3600))

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['bemfarma.platform.auth.authentication.JwtAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_THROTTLE_RATES': {'accounts_auth': os.environ.get('ACCOUNTS_AUTH_THROTTLE_RATE', '10/minute')},
    'EXCEPTION_HANDLER': 'bemfarma.platform.http.drf.exception_handler.coded_exception_handler',
}

REDIS_URL = require_env('REDIS_URL')
CELERY_BROKER_URL = REDIS_URL

# Cache (and DRF throttle counters) in its own Redis database, shared by every process.
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': require_env('REDIS_CACHE_URL'),
    },
}
CELERY_TASK_ALWAYS_EAGER = False
CELERY_TIMEZONE = TIME_ZONE
CELERY_WORKER_HIJACK_ROOT_LOGGER = False

KAFKA_BOOTSTRAP_SERVERS = require_env('KAFKA_BOOTSTRAP_SERVERS')

# Inventory reservation TTL. 15 minutes is the proposed study default (ADR 0010), not a Pix requirement.
INVENTORY_RESERVATION_TTL = timedelta(seconds=env_positive_int('INVENTORY_RESERVATION_TTL_SECONDS', 900))

# How often Celery beat runs the inventory expiration task.
INVENTORY_EXPIRATION_INTERVAL = timedelta(
    seconds=env_positive_int('INVENTORY_EXPIRATION_INTERVAL_SECONDS', 60)
)

# Outbox relay (ADR 0004, ADR 0012): publication delay after commit and attempts before an event is dead.
MESSAGING_RELAY_INTERVAL = timedelta(seconds=env_positive_int('MESSAGING_RELAY_INTERVAL_SECONDS', 5))
MESSAGING_MAX_PUBLISH_ATTEMPTS = env_positive_int('MESSAGING_MAX_PUBLISH_ATTEMPTS', 10)
# Event contracts whose topics (and dead-letter topics) `ensure_kafka_topics` creates; the broker
# does not auto-create topics.
MESSAGING_EVENT_CONTRACTS = [*INVENTORY_PUBLISHED_EVENTS]
KAFKA_TOPIC_PARTITIONS = env_positive_int('KAFKA_TOPIC_PARTITIONS', 3)
KAFKA_REPLICATION_FACTOR = env_positive_int('KAFKA_REPLICATION_FACTOR', 1)

# Architecture explorer (/docs-diagram, ADR 0014): staff-only in DEBUG, disabled otherwise unless set.
try:
    DOCS_DIAGRAM_ACCESS: DocsDiagramAccess = parse_docs_diagram_access(
        os.environ.get('DOCS_DIAGRAM_ACCESS'), debug=DEBUG
    )
except UnsupportedDocsDiagramAccessError as error:
    raise ImproperlyConfigured(str(error)) from error
DOCS_DIAGRAM_DATA_PATH = BASE_DIR / 'generated' / 'architecture.json'

CELERY_BEAT_SCHEDULE = {
    'messaging-relay-outbox': {
        'task': 'messaging.relay_outbox',
        'schedule': MESSAGING_RELAY_INTERVAL,
    },
    'inventory-expire-reservations': {
        'task': 'inventory.expire_reservations',
        'schedule': INVENTORY_EXPIRATION_INTERVAL,
    },
}
