"""Immutable data transfer objects exposed by the catalog public API."""

import uuid
from dataclasses import dataclass
from datetime import date

from bemfarma.shared.money import Money


@dataclass(frozen=True, slots=True)
class ProductInput:
    sku_code: str
    name: str
    active_ingredient: str
    concentration: str
    presentation: str
    manufacturer: str
    anvisa_registration: str
    ean: str
    label_classification: str
    product_type: str
    continuous_use: bool


@dataclass(frozen=True, slots=True)
class ProductDTO:
    id: uuid.UUID
    sku_code: str
    name: str
    active_ingredient: str
    concentration: str
    presentation: str
    manufacturer: str
    anvisa_registration: str
    ean: str
    label_classification: str
    product_type: str
    continuous_use: bool
    is_active: bool


@dataclass(frozen=True, slots=True)
class ProductPage:
    items: tuple[ProductDTO, ...]
    total: int
    limit: int
    offset: int


@dataclass(frozen=True, slots=True)
class PmcDTO:
    product_id: uuid.UUID
    state: str
    max_price: Money
    source: str
    effective_from: date
    effective_to: date | None
