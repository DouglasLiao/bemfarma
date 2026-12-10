"""Record domain events in the outbox inside the caller's transaction."""

import logging
import uuid

from sqlalchemy.orm import Session

from bemfarma.platform.messaging.contracts import DomainEvent
from bemfarma.platform.messaging.exceptions import OutboxOutsideTransactionError
from bemfarma.platform.messaging.models import OutboxEvent
from bemfarma.platform.persistence import utc_now

logger = logging.getLogger(__name__)


def record_event(session: Session, event: DomainEvent) -> uuid.UUID:
    """Store `event` for publication after commit and return its event ID.

    Must run inside `atomic(session)` together with the state change, so the event exists if and
    only if that change commits.
    """
    if not session.in_transaction():
        raise OutboxOutsideTransactionError(f'{event.event_type} must be recorded inside a transaction.')
    row = OutboxEvent(
        event_id=uuid.uuid4(),
        event_type=event.event_type,
        version=event.version,
        aggregate_id=event.aggregate_id,
        payload=event.payload,
        occurred_at=utc_now(),
    )
    session.add(row)
    session.flush()
    logger.info(
        'messaging.event_recorded',
        extra={'event_id': str(row.event_id), 'event_type': event.event_type, 'version': event.version},
    )
    return row.event_id
