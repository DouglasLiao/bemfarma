"""In-memory stand-ins for the broker ports."""

from collections.abc import Sequence
from dataclasses import dataclass, field

from bemfarma.platform.messaging.contracts import EventEnvelope
from bemfarma.platform.messaging.ports import DeliveryReport


@dataclass
class RecordingPublisher:
    failure: str | None = None
    published: list[EventEnvelope] = field(default_factory=list)

    def publish(self, envelopes: Sequence[EventEnvelope]) -> list[DeliveryReport]:
        if self.failure is None:
            self.published.extend(envelopes)
        return [DeliveryReport(envelope.event_id, self.failure) for envelope in envelopes]


@dataclass(frozen=True, slots=True)
class DeadLetter:
    topic: str
    value: bytes | None
    reason: str


@dataclass
class RecordingDeadLetters:
    records: list[DeadLetter] = field(default_factory=list)

    def dead_letter(self, *, topic: str, key: bytes | None, value: bytes | None, reason: str) -> None:
        self.records.append(DeadLetter(topic, value, reason))
