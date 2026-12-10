"""Idempotent consumption: the inbox row and the consumer's local effects commit together."""

import logging

from django.db import transaction

from bemfarma.platform.messaging.contracts import EventEnvelope
from bemfarma.platform.messaging.models import InboxEntry
from bemfarma.platform.messaging.ports import EventHandler

logger = logging.getLogger(__name__)


def apply_once(*, consumer: str, envelope: EventEnvelope, handler: EventHandler) -> bool:
    """Run `handler` unless `consumer` already applied this event; return whether it ran.

    The unique `(consumer, event_id)` row is inserted in the same transaction as the handler's
    writes. A concurrent duplicate waits on that row and then sees it; if the handler raises,
    both roll back and the event can be retried.
    """
    with transaction.atomic():
        _, created = InboxEntry.objects.get_or_create(
            consumer=consumer, event_id=envelope.event_id, defaults={'event_type': envelope.event_type}
        )
        if not created:
            logger.info(
                'messaging.event_duplicate_skipped',
                extra={'consumer': consumer, 'event_id': str(envelope.event_id)},
            )
            return False
        handler(envelope)
    logger.info(
        'messaging.event_processed',
        extra={'consumer': consumer, 'event_id': str(envelope.event_id), 'event_type': envelope.event_type},
    )
    return True
