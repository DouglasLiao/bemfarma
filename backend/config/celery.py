"""Celery application. The broker is Redis; tasks are discovered in each context.

Celery still reads its configuration from the Django settings until the cleanup step of
ADR 0015; tasks reach the database through the SQLAlchemy session factory configured here.
"""

import os

from celery import Celery
from celery.signals import worker_process_init
from sqlalchemy import Engine

from bemfarma.platform.database import (
    configure_session_factory,
    create_database_engine,
    create_session_factory,
)
from config.environment import get_settings

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('bemfarma')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

engine: Engine = create_database_engine(get_settings().database_url)
configure_session_factory(create_session_factory(engine))


@worker_process_init.connect
def reset_pool_after_fork(**kwargs: object) -> None:
    """Forked worker processes must not reuse the parent's pooled connections."""
    engine.dispose(close=False)
