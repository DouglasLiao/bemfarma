"""Wiring of the Kafka publisher and the relay settings used by the messaging tasks.

The process entry point (the Celery app, or a CLI command) calls `configure_messaging` once with
values from the application settings; the platform never reads the configuration itself.
"""

from dataclasses import dataclass
from functools import cache

from bemfarma.platform.messaging.kafka import KafkaEventPublisher


@dataclass(frozen=True, slots=True)
class MessagingSettings:
    bootstrap_servers: str
    max_publish_attempts: int


_configured: dict[str, MessagingSettings] = {}
_SETTINGS_KEY = 'messaging'


def configure_messaging(settings: MessagingSettings) -> None:
    _configured[_SETTINGS_KEY] = settings
    get_event_publisher.cache_clear()


def get_messaging_settings() -> MessagingSettings:
    settings = _configured.get(_SETTINGS_KEY)
    if settings is None:
        raise RuntimeError(
            'Messaging is not configured; the process entry point must call configure_messaging().'
        )
    return settings


@cache
def get_event_publisher() -> KafkaEventPublisher:
    """One producer per process; confluent-kafka producers are thread-safe and meant to be reused."""
    return KafkaEventPublisher(bootstrap_servers=get_messaging_settings().bootstrap_servers)
