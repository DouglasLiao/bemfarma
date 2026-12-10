"""Round trips against the Kafka broker of the Compose environment."""

import time
import uuid

import pytest
from confluent_kafka import Consumer
from sqlalchemy.orm import Session

from bemfarma.platform.database import atomic
from bemfarma.platform.messaging.constants import DEAD_LETTER_SUFFIX, HEADER_DEAD_LETTER_REASON
from bemfarma.platform.messaging.contracts import EventEnvelope
from bemfarma.platform.messaging.kafka import KafkaEventPublisher, ensure_topics
from bemfarma.platform.messaging.outbox import record_event
from bemfarma.platform.messaging.relay import relay_outbox
from bemfarma.platform.messaging.tests.constants import KAFKA_WAIT_SECONDS, TEST_TOPIC
from bemfarma.platform.messaging.tests.factories import domain_event

pytestmark = pytest.mark.kafka


@pytest.fixture(autouse=True, scope='module')
def test_topics(kafka_bootstrap_servers: str) -> None:
    ensure_topics(
        bootstrap_servers=kafka_bootstrap_servers,
        topics=[TEST_TOPIC, f'{TEST_TOPIC}{DEAD_LETTER_SUFFIX}'],
        partitions=1,
        replication_factor=1,
    )


def read_values(
    bootstrap_servers: str, topic: str, wanted_key: bytes
) -> list[tuple[bytes | None, str | None]]:
    """Read `topic` from the beginning until a record with `wanted_key` appears."""
    consumer = Consumer(
        {
            'bootstrap.servers': bootstrap_servers,
            'group.id': f'messaging-test-{uuid.uuid4()}',
            'auto.offset.reset': 'earliest',
            'enable.auto.commit': False,
        }
    )
    consumer.subscribe([topic])
    deadline = time.monotonic() + KAFKA_WAIT_SECONDS
    try:
        while time.monotonic() < deadline:
            message = consumer.poll(1.0)
            if message is None or message.error() is not None or message.key() != wanted_key:
                continue
            headers = message.headers() or []
            pairs = list(headers.items()) if isinstance(headers, dict) else headers
            reasons = [value for name, value in pairs if name == HEADER_DEAD_LETTER_REASON]
            reason = reasons[0].decode() if reasons and isinstance(reasons[0], bytes) else None
            return [(message.value(), reason)]
    finally:
        consumer.close()
    return []


def test_relay_publishes_outbox_events_to_kafka(session: Session, kafka_bootstrap_servers: str) -> None:
    aggregate_id = uuid.uuid4()
    with atomic(session):
        event_id = record_event(session, domain_event(aggregate_id))
    publisher = KafkaEventPublisher(bootstrap_servers=kafka_bootstrap_servers)

    assert relay_outbox(session, publisher).published == 1

    [(value, _)] = read_values(kafka_bootstrap_servers, TEST_TOPIC, str(aggregate_id).encode())
    assert EventEnvelope.from_json(value).event_id == event_id


def test_dead_letters_keep_the_record_and_the_reason(kafka_bootstrap_servers: str) -> None:
    key = str(uuid.uuid4()).encode()
    publisher = KafkaEventPublisher(bootstrap_servers=kafka_bootstrap_servers)

    publisher.dead_letter(topic=TEST_TOPIC, key=key, value=b'poison', reason='handler failed')

    assert read_values(kafka_bootstrap_servers, f'{TEST_TOPIC}{DEAD_LETTER_SUFFIX}', key) == [
        (b'poison', 'handler failed')
    ]


def test_ensuring_existing_topics_is_a_no_op(kafka_bootstrap_servers: str) -> None:
    assert (
        ensure_topics(
            bootstrap_servers=kafka_bootstrap_servers,
            topics=[TEST_TOPIC],
            partitions=1,
            replication_factor=1,
        )
        == []
    )
