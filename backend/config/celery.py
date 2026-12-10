"""Celery application: Redis broker, tasks of each context, and the beat schedule.

Run as `celery -A config.celery worker` and `celery -A config.celery beat`. Tasks reach the
database through the session factory configured here and publish through the configured Kafka
settings.
"""

from datetime import timedelta

from celery import Celery
from celery.signals import worker_process_init
from sqlalchemy import Engine

from bemfarma.platform.database import (
    configure_session_factory,
    create_database_engine,
    create_session_factory,
)
from bemfarma.platform.logging import configure_logging
from bemfarma.platform.messaging.dependencies import MessagingSettings, configure_messaging
from config.constants import (
    CELERY_APP_NAME,
    CELERY_TASK_MODULES,
    EXPIRE_RESERVATIONS_TASK,
    FRAMEWORK_LOGGERS,
    RELAY_OUTBOX_TASK,
    TIME_ZONE,
)
from config.environment import get_settings

settings = get_settings()
configure_logging(settings.log_level, FRAMEWORK_LOGGERS)

app = Celery(CELERY_APP_NAME, broker=settings.redis_url, include=list(CELERY_TASK_MODULES))
app.conf.update(
    timezone=TIME_ZONE,
    task_always_eager=False,
    worker_hijack_root_logger=False,
    beat_schedule={
        'messaging-relay-outbox': {
            'task': RELAY_OUTBOX_TASK,
            'schedule': timedelta(seconds=settings.messaging_relay_interval_seconds),
        },
        'inventory-expire-reservations': {
            'task': EXPIRE_RESERVATIONS_TASK,
            'schedule': timedelta(seconds=settings.inventory_expiration_interval_seconds),
        },
    },
)

engine: Engine = create_database_engine(settings.database_url)
configure_session_factory(create_session_factory(engine))
configure_messaging(
    MessagingSettings(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        max_publish_attempts=settings.messaging_max_publish_attempts,
    )
)


@worker_process_init.connect
def reset_pool_after_fork(**kwargs: object) -> None:
    """Forked worker processes must not reuse the parent's pooled connections."""
    engine.dispose(close=False)
