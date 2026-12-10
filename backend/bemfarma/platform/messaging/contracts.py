"""Versioned event contracts and their JSON envelope on Kafka."""

import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Self

from bemfarma.platform.messaging.constants import EVENT_TYPE_PATTERN, TOPIC_PREFIX
from bemfarma.platform.messaging.exceptions import InvalidEnvelopeError, InvalidEventError

type JsonValue = str | int | float | bool | None | list[JsonValue] | dict[str, JsonValue]
type JsonObject = dict[str, JsonValue]


@dataclass(frozen=True, slots=True)
class DomainEvent:
    """A fact a context records in its outbox, e.g. `inventory.reservation_created` v1."""

    event_type: str
    version: int
    aggregate_id: uuid.UUID
    payload: JsonObject

    def __post_init__(self) -> None:
        if not EVENT_TYPE_PATTERN.fullmatch(self.event_type):
            raise InvalidEventError(f'Event type must look like "<context>.<fact>", got {self.event_type!r}.')
        if self.version < 1:
            raise InvalidEventError(f'Event version must be at least 1, got {self.version}.')


@dataclass(frozen=True, slots=True)
class EventEnvelope:
    """What travels on Kafka: the event plus its identity and occurrence time."""

    event_id: uuid.UUID
    event_type: str
    version: int
    aggregate_id: uuid.UUID
    occurred_at: datetime
    payload: JsonObject

    @property
    def topic(self) -> str:
        return topic_for(self.event_type, self.version)

    def to_json(self) -> bytes:
        body: JsonObject = {
            'event_id': str(self.event_id),
            'event_type': self.event_type,
            'version': self.version,
            'aggregate_id': str(self.aggregate_id),
            'occurred_at': self.occurred_at.isoformat(),
            'payload': self.payload,
        }
        return json.dumps(body, separators=(',', ':'), sort_keys=True).encode()

    @classmethod
    def from_json(cls, raw: bytes | None) -> Self:
        if raw is None:
            raise InvalidEnvelopeError('Record has no value.')
        try:
            body: JsonValue = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise InvalidEnvelopeError('Record value is not JSON.') from error
        if not isinstance(body, dict):
            raise InvalidEnvelopeError('Envelope must be a JSON object.')
        payload = body.get('payload')
        version = body.get('version')
        if not isinstance(payload, dict):
            raise InvalidEnvelopeError('Envelope payload must be a JSON object.')
        if not isinstance(version, int) or isinstance(version, bool):
            raise InvalidEnvelopeError('Envelope version must be an integer.')
        try:
            return cls(
                event_id=uuid.UUID(_text(body, 'event_id')),
                event_type=_text(body, 'event_type'),
                version=version,
                aggregate_id=uuid.UUID(_text(body, 'aggregate_id')),
                occurred_at=datetime.fromisoformat(_text(body, 'occurred_at')),
                payload=payload,
            )
        except ValueError as error:
            raise InvalidEnvelopeError(f'Envelope has an invalid identifier or timestamp: {error}') from error


def topic_for(event_type: str, version: int) -> str:
    """Kafka topic of an event contract: `bemfarma.<context>.<fact>.v<version>`."""
    return f'{TOPIC_PREFIX}.{event_type}.v{version}'


def _text(body: dict[str, JsonValue], key: str) -> str:
    value = body.get(key)
    if not isinstance(value, str):
        raise InvalidEnvelopeError(f'Envelope field {key!r} must be a string.')
    return value
