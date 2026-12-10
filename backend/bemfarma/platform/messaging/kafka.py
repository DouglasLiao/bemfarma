"""Kafka adapters (confluent-kafka): outbox publisher, dead-letter publisher, consumer loop."""

import logging
import uuid
from collections.abc import Callable, Sequence

from confluent_kafka import Consumer, KafkaError, KafkaException, Producer
from confluent_kafka.admin import AdminClient
from confluent_kafka.cimpl import NewTopic

from bemfarma.platform.database import SessionFactory
from bemfarma.platform.messaging.constants import (
    DEAD_LETTER_SUFFIX,
    DEFAULT_CONSUMER_POLL_SECONDS,
    DEFAULT_MAX_HANDLER_ATTEMPTS,
    DEFAULT_PUBLISH_TIMEOUT_SECONDS,
    HEADER_DEAD_LETTER_REASON,
    HEADER_EVENT_ID,
    HEADER_EVENT_TYPE,
    HEADER_EVENT_VERSION,
)
from bemfarma.platform.messaging.consumer import consume_record
from bemfarma.platform.messaging.contracts import EventEnvelope
from bemfarma.platform.messaging.exceptions import MessagingError
from bemfarma.platform.messaging.ports import DeliveryReport, EventHandler

logger = logging.getLogger(__name__)


class KafkaEventPublisher:
    """Idempotent producer (`acks=all`); every publish waits for the broker's acknowledgements."""

    def __init__(
        self, *, bootstrap_servers: str, timeout_seconds: float = DEFAULT_PUBLISH_TIMEOUT_SECONDS
    ) -> None:
        self._producer = Producer(
            {
                'bootstrap.servers': bootstrap_servers,
                'client.id': 'bemfarma-outbox-relay',
                'acks': 'all',
                'enable.idempotence': True,
            }
        )
        self._timeout_seconds = timeout_seconds

    def publish(self, envelopes: Sequence[EventEnvelope]) -> list[DeliveryReport]:
        errors: dict[uuid.UUID, str | None] = {}
        for envelope in envelopes:
            try:
                self._producer.produce(
                    envelope.topic,
                    value=envelope.to_json(),
                    key=str(envelope.aggregate_id).encode(),
                    headers=[
                        (HEADER_EVENT_ID, str(envelope.event_id)),
                        (HEADER_EVENT_TYPE, envelope.event_type),
                        (HEADER_EVENT_VERSION, str(envelope.version)),
                    ],
                    on_delivery=_delivery_recorder(errors, envelope.event_id),
                )
            except (BufferError, KafkaException) as error:
                errors[envelope.event_id] = repr(error)
        self._producer.flush(self._timeout_seconds)
        return [
            DeliveryReport(
                envelope.event_id, errors.get(envelope.event_id, 'delivery not acknowledged in time')
            )
            for envelope in envelopes
        ]

    def dead_letter(self, *, topic: str, key: bytes | None, value: bytes | None, reason: str) -> None:
        errors: dict[uuid.UUID, str | None] = {}
        marker = uuid.uuid4()
        self._producer.produce(
            f'{topic}{DEAD_LETTER_SUFFIX}',
            value=value,
            key=key,
            headers=[(HEADER_DEAD_LETTER_REASON, reason)],
            on_delivery=_delivery_recorder(errors, marker),
        )
        self._producer.flush(self._timeout_seconds)
        if marker not in errors or errors[marker] is not None:
            raise MessagingError(f'Dead-letter publish to {topic}{DEAD_LETTER_SUFFIX} failed.')


def run_consumer(
    session_factory: SessionFactory,
    *,
    consumer_name: str,
    topics: Sequence[str],
    handler: EventHandler,
    bootstrap_servers: str,
    dead_letters: KafkaEventPublisher,
    should_stop: Callable[[], bool],
    max_attempts: int = DEFAULT_MAX_HANDLER_ATTEMPTS,
    poll_seconds: float = DEFAULT_CONSUMER_POLL_SECONDS,
) -> None:
    """Consume `topics` as group `consumer_name`, committing each offset after it is handled.

    Each record gets its own session, so a failed record never leaves state behind for the next.
    """
    consumer = Consumer(
        {
            'bootstrap.servers': bootstrap_servers,
            'group.id': consumer_name,
            'enable.auto.commit': False,
            'auto.offset.reset': 'earliest',
        }
    )
    consumer.subscribe(list(topics))
    logger.info('messaging.consumer_started', extra={'consumer': consumer_name, 'topics': list(topics)})
    try:
        while not should_stop():
            message = consumer.poll(poll_seconds)
            if message is None:
                continue
            kafka_error = message.error()
            if kafka_error is not None:
                logger.warning(
                    'messaging.consumer_poll_error',
                    extra={'consumer': consumer_name, 'error': str(kafka_error)},
                )
                continue
            with session_factory() as session:
                consume_record(
                    session,
                    consumer=consumer_name,
                    topic=message.topic() or '',
                    key=message.key(),
                    value=message.value(),
                    handler=handler,
                    dead_letters=dead_letters,
                    max_attempts=max_attempts,
                )
            consumer.commit(message=message, asynchronous=False)
    finally:
        consumer.close()
        logger.info('messaging.consumer_stopped', extra={'consumer': consumer_name})


def _delivery_recorder(
    errors: dict[uuid.UUID, str | None], event_id: uuid.UUID
) -> Callable[[KafkaError | None, object], None]:
    def record(error: KafkaError | None, _message: object) -> None:
        errors[event_id] = None if error is None else str(error)

    return record


def ensure_topics(
    *, bootstrap_servers: str, topics: Sequence[str], partitions: int, replication_factor: int
) -> list[str]:
    """Create the missing `topics`; return the ones created. Existing topics are left unchanged."""
    admin = AdminClient({'bootstrap.servers': bootstrap_servers})
    futures = admin.create_topics(
        [
            NewTopic(topic, num_partitions=partitions, replication_factor=replication_factor)
            for topic in topics
        ]
    )
    created: list[str] = []
    for topic, future in futures.items():
        try:
            future.result()
        except KafkaException as error:
            if error.args[0].code() != KafkaError.TOPIC_ALREADY_EXISTS:
                raise
            continue
        created.append(topic)
    logger.info(
        'messaging.topics_ensured', extra={'created_topics': created, 'requested_topics': len(topics)}
    )
    return created
