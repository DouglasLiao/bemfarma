"""Immutable data transfer objects exposed by the accounts public API."""

import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class CustomerDTO:
    id: uuid.UUID
    email: str
    full_name: str
    masked_cpf: str | None


@dataclass(frozen=True, slots=True)
class AddressInput:
    recipient_name: str
    postal_code: str
    street: str
    number: str
    district: str
    city: str
    state: str
    complement: str = ''


@dataclass(frozen=True, slots=True)
class AddressDTO:
    id: uuid.UUID
    customer_id: uuid.UUID
    recipient_name: str
    postal_code: str
    street: str
    number: str
    complement: str
    district: str
    city: str
    state: str
    is_default: bool


@dataclass(frozen=True, slots=True)
class TokenPairDTO:
    access_token: str
    refresh_token: str
    access_expires_at: datetime
    refresh_expires_at: datetime
