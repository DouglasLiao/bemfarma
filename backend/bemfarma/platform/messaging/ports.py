"""Broker-facing contracts, so the relay and consumers can be tested without Kafka."""

import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy.orm import Session

from bemfarma.platform.messaging.contracts import EventEnvelope


@dataclass(frozen=True, slots=True)
class DeliveryReport:
    event_id: uuid.UUID
    error: str | None

    @property
    def delivered(self) -> bool:
        return self.error is None


class EventPublisher(Protocol):
    def publish(self, envelopes: Sequence[EventEnvelope]) -> list[DeliveryReport]:
        """Publish every envelope and wait for the broker's acknowledgement of each one."""
        ...


class DeadLetterPublisher(Protocol):
    def dead_letter(self, *, topic: str, key: bytes | None, value: bytes | None, reason: str) -> None:
        """Copy a record that could not be processed to `<topic>.dlq` and wait for the ack."""
        ...


# Applies one event's local effects with the session whose transaction also holds the inbox row.
type EventHandler = Callable[[Session, EventEnvelope], None]
