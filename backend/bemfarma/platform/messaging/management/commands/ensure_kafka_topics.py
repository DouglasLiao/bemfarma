"""Create the Kafka topics (and dead-letter topics) of every declared event contract."""

from django.conf import settings
from django.core.management.base import BaseCommand

from bemfarma.platform.messaging.constants import DEAD_LETTER_SUFFIX
from bemfarma.platform.messaging.contracts import topic_for
from bemfarma.platform.messaging.kafka import ensure_topics


class Command(BaseCommand):
    help = 'Create the Kafka topics of settings.MESSAGING_EVENT_CONTRACTS; safe to run repeatedly.'

    def handle(self, *args: str, **options: str) -> None:
        topics = sorted(
            {
                name
                for event_type, version in settings.MESSAGING_EVENT_CONTRACTS
                for name in (
                    topic_for(event_type, version),
                    f'{topic_for(event_type, version)}{DEAD_LETTER_SUFFIX}',
                )
            }
        )
        created = ensure_topics(
            bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
            topics=topics,
            partitions=settings.KAFKA_TOPIC_PARTITIONS,
            replication_factor=settings.KAFKA_REPLICATION_FACTOR,
        )
        self.stdout.write(f'{len(created)} created, {len(topics) - len(created)} already present.')
