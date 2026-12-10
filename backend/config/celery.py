"""Celery application. The broker is Redis; tasks are discovered in each context."""

import os

from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('bemfarma')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()
