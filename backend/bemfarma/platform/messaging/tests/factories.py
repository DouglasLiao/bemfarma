"""Builders of messaging test data."""

import uuid

from bemfarma.platform.messaging.contracts import DomainEvent, EventEnvelope
from bemfarma.platform.messaging.tests.constants import TEST_EVENT_TYPE
from bemfarma.platform.persistence import utc_now


def domain_event(aggregate_id: uuid.UUID | None = None) -> DomainEvent:
    return DomainEvent(
        event_type=TEST_EVENT_TYPE,
        version=1,
        aggregate_id=aggregate_id or uuid.uuid4(),
        payload={'quantity': 2, 'tags': ['a', 'b'], 'note': None},
    )


def envelope() -> EventEnvelope:
    event = domain_event()
    return EventEnvelope(
        event_id=uuid.uuid4(),
        event_type=event.event_type,
        version=event.version,
        aggregate_id=event.aggregate_id,
        occurred_at=utc_now(),
        payload=event.payload,
    )
