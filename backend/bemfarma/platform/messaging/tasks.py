"""Celery tasks of the messaging platform."""

from celery import shared_task
from django.conf import settings

from bemfarma.platform.database import get_session_factory
from bemfarma.platform.messaging.dependencies import get_event_publisher
from bemfarma.platform.messaging.relay import relay_outbox


@shared_task(name='messaging.relay_outbox')
def relay_outbox_task() -> int:
    """Publish pending outbox events to Kafka (scheduled by Celery beat); return how many."""
    with get_session_factory()() as session:
        result = relay_outbox(
            session, get_event_publisher(), max_attempts=settings.MESSAGING_MAX_PUBLISH_ATTEMPTS
        )
    return result.published
