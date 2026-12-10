"""Idempotent consumption: the inbox row and the consumer's local effects commit together."""

import logging

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from bemfarma.platform.database import atomic
from bemfarma.platform.messaging.contracts import EventEnvelope
from bemfarma.platform.messaging.models import InboxEntry
from bemfarma.platform.messaging.ports import EventHandler
from bemfarma.platform.persistence import utc_now

logger = logging.getLogger(__name__)


def apply_once(session: Session, *, consumer: str, envelope: EventEnvelope, handler: EventHandler) -> bool:
    """Run `handler` unless `consumer` already applied this event; return whether it ran.

    The unique `(consumer, event_id)` row is inserted in the same transaction as the handler's
    writes. A concurrent duplicate waits on that row and then skips it; if the handler raises,
    both roll back and the event can be retried.
    """
    with atomic(session):
        inserted = session.execute(
            insert(InboxEntry)
            .values(
                consumer=consumer,
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                processed_at=utc_now(),
            )
            .on_conflict_do_nothing(constraint='msg_inbox_consumer_event_uniq')
            .returning(InboxEntry.id)
        ).scalar_one_or_none()
        if inserted is None:
            logger.info(
                'messaging.event_duplicate_skipped',
                extra={'consumer': consumer, 'event_id': str(envelope.event_id)},
            )
            return False
        handler(session, envelope)
    logger.info(
        'messaging.event_processed',
        extra={'consumer': consumer, 'event_id': str(envelope.event_id), 'event_type': envelope.event_type},
    )
    return True
