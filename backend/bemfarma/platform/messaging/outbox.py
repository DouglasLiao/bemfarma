"""Record domain events in the outbox inside the caller's transaction."""

import logging
import uuid

from django.db import transaction
from django.utils import timezone

from bemfarma.platform.messaging.contracts import DomainEvent
from bemfarma.platform.messaging.exceptions import OutboxOutsideTransactionError
from bemfarma.platform.messaging.models import OutboxEvent

logger = logging.getLogger(__name__)


def record_event(event: DomainEvent) -> uuid.UUID:
    """Store `event` for publication after commit and return its event ID.

    Must run inside `transaction.atomic()` together with the state change, so the event
    exists if and only if that change commits.
    """
    if not transaction.get_connection().in_atomic_block:
        raise OutboxOutsideTransactionError(f'{event.event_type} must be recorded inside a transaction.')
    row = OutboxEvent.objects.create(
        event_type=event.event_type,
        version=event.version,
        aggregate_id=event.aggregate_id,
        payload=event.payload,
        occurred_at=timezone.now(),
    )
    logger.info(
        'messaging.event_recorded',
        extra={'event_id': str(row.event_id), 'event_type': event.event_type, 'version': event.version},
    )
    return row.event_id
