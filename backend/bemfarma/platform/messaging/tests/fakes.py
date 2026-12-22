"""In-memory stand-ins for the broker ports."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from bemfarma.platform.messaging.contracts import EventEnvelope
from bemfarma.platform.messaging.ports import DeliveryReport


@dataclass
class RecordingPublisher:
    """Acknowledges every envelope, except all of them when `failure` is set, or those in `failing`.

    With `probe`, each publish call also records whether that session had a transaction open.
    """

    failure: str | None = None
    failing: dict[uuid.UUID, str] = field(default_factory=dict)
    probe: Session | None = None
    published: list[EventEnvelope] = field(default_factory=list)
    attempted: list[uuid.UUID] = field(default_factory=list)
    transaction_open: list[bool] = field(default_factory=list)

    def publish(self, envelopes: Sequence[EventEnvelope]) -> list[DeliveryReport]:
        if self.probe is not None:
            self.transaction_open.append(self.probe.in_transaction())
        reports: list[DeliveryReport] = []
        for envelope in envelopes:
            self.attempted.append(envelope.event_id)
            error = self.failing.get(envelope.event_id, self.failure)
            if error is None:
                self.published.append(envelope)
            reports.append(DeliveryReport(envelope.event_id, error))
        return reports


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
