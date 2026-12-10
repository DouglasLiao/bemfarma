"""Wiring of the Kafka publisher used by the relay task."""

from functools import cache

from django.conf import settings

from bemfarma.platform.messaging.kafka import KafkaEventPublisher


@cache
def get_event_publisher() -> KafkaEventPublisher:
    """One producer per process; confluent-kafka producers are thread-safe and meant to be reused."""
    return KafkaEventPublisher(bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS)
