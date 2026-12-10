import uuid

import pytest

from bemfarma.platform.messaging.contracts import DomainEvent, EventEnvelope, topic_for
from bemfarma.platform.messaging.exceptions import InvalidEnvelopeError, InvalidEventError
from bemfarma.platform.messaging.tests.constants import TEST_EVENT_TYPE, TEST_TOPIC
from bemfarma.platform.messaging.tests.factories import envelope


@pytest.mark.parametrize('event_type', ['reservation_created', 'Inventory.created', 'inventory.', 'a.b.c'])
def test_event_type_must_name_context_and_fact(event_type: str) -> None:
    with pytest.raises(InvalidEventError):
        DomainEvent(event_type=event_type, version=1, aggregate_id=uuid.uuid4(), payload={})


def test_event_version_starts_at_one() -> None:
    with pytest.raises(InvalidEventError):
        DomainEvent(event_type=TEST_EVENT_TYPE, version=0, aggregate_id=uuid.uuid4(), payload={})


def test_topic_carries_the_contract_version() -> None:
    assert topic_for(TEST_EVENT_TYPE, 1) == TEST_TOPIC


def test_envelope_round_trips_through_json() -> None:
    original = envelope()

    assert EventEnvelope.from_json(original.to_json()) == original


@pytest.mark.parametrize(
    'raw',
    [
        None,
        b'not json',
        b'[]',
        b'{"payload": [], "version": 1}',
        b'{"payload": {}, "version": true}',
        b'{"payload": {}, "version": 1, "event_id": "x", "event_type": "a.b", '
        b'"aggregate_id": "x", "occurred_at": "2026-12-10T00:00:00+00:00"}',
    ],
)
def test_invalid_envelopes_are_rejected(raw: bytes | None) -> None:
    with pytest.raises(InvalidEnvelopeError):
        EventEnvelope.from_json(raw)
