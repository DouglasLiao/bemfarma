import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from bemfarma.platform.database import atomic
from bemfarma.platform.messaging.constants import ConsumeOutcome
from bemfarma.platform.messaging.consumer import consume_record
from bemfarma.platform.messaging.contracts import EventEnvelope
from bemfarma.platform.messaging.inbox import apply_once
from bemfarma.platform.messaging.models import InboxEntry
from bemfarma.platform.messaging.tests.constants import TEST_CONSUMER, TEST_TOPIC
from bemfarma.platform.messaging.tests.factories import envelope
from bemfarma.platform.messaging.tests.fakes import RecordingDeadLetters


class FlakyHandler:
    """Fails `failures` times, then records every envelope it applies."""

    def __init__(self, failures: int = 0) -> None:
        self.failures = failures
        self.applied: list[EventEnvelope] = []

    def __call__(self, session: Session, event: EventEnvelope) -> None:
        if self.failures:
            self.failures -= 1
            raise RuntimeError('transient failure')
        self.applied.append(event)


def consume(
    session: Session, raw: bytes | None, handler: FlakyHandler, dead_letters: RecordingDeadLetters
) -> ConsumeOutcome:
    return consume_record(
        session,
        consumer=TEST_CONSUMER,
        topic=TEST_TOPIC,
        key=None,
        value=raw,
        handler=handler,
        dead_letters=dead_letters,
        max_attempts=3,
        backoff_seconds=0,
    )


def inbox_count(session: Session) -> int:
    with atomic(session):
        return session.scalar(select(func.count()).select_from(InboxEntry)) or 0


def test_an_event_is_applied_once_per_consumer(session: Session) -> None:
    event = envelope()
    handler = FlakyHandler()

    assert apply_once(session, consumer=TEST_CONSUMER, envelope=event, handler=handler)
    assert not apply_once(session, consumer=TEST_CONSUMER, envelope=event, handler=handler)
    assert apply_once(session, consumer='another-consumer', envelope=event, handler=handler)
    assert handler.applied == [event, event]


def test_a_failing_handler_leaves_no_inbox_entry(session: Session) -> None:
    with pytest.raises(RuntimeError):
        apply_once(session, consumer=TEST_CONSUMER, envelope=envelope(), handler=FlakyHandler(failures=1))

    assert inbox_count(session) == 0


def test_transient_failures_are_retried(session: Session) -> None:
    event = envelope()
    handler = FlakyHandler(failures=2)
    dead_letters = RecordingDeadLetters()

    assert consume(session, event.to_json(), handler, dead_letters) == ConsumeOutcome.PROCESSED
    assert consume(session, event.to_json(), handler, dead_letters) == ConsumeOutcome.DUPLICATE
    assert handler.applied == [event]
    assert dead_letters.records == []


def test_exhausted_retries_and_invalid_records_go_to_the_dead_letter_topic(session: Session) -> None:
    dead_letters = RecordingDeadLetters()
    raw = envelope().to_json()

    assert consume(session, raw, FlakyHandler(failures=3), dead_letters) == ConsumeOutcome.DEAD_LETTERED
    assert consume(session, b'garbage', FlakyHandler(), dead_letters) == ConsumeOutcome.DEAD_LETTERED
    assert [(record.topic, record.value) for record in dead_letters.records] == [
        (TEST_TOPIC, raw),
        (TEST_TOPIC, b'garbage'),
    ]
    assert inbox_count(session) == 0
