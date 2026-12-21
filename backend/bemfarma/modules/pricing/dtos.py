"""Immutable data transfer objects exposed by the pricing public API."""

import uuid
from dataclasses import dataclass
from datetime import date

from bemfarma.shared.money import Money


@dataclass(frozen=True, slots=True)
class ProductPriceInput:
    product_id: uuid.UUID
    tier: str
    price: Money
    effective_from: date
    effective_to: date | None


@dataclass(frozen=True, slots=True)
class ProductPriceDTO:
    id: uuid.UUID
    product_id: uuid.UUID
    tier: str
    price: Money
    effective_from: date
    effective_to: date | None


@dataclass(frozen=True, slots=True)
class PromotionInput:
    name: str
    product_id: uuid.UUID
    discount_kind: str
    discount_value: int
    stackable: bool
    effective_from: date
    effective_to: date | None


@dataclass(frozen=True, slots=True)
class PromotionDTO:
    id: uuid.UUID
    name: str
    product_id: uuid.UUID
    discount_kind: str
    discount_value: int
    stackable: bool
    is_active: bool
    effective_from: date
    effective_to: date | None


@dataclass(frozen=True, slots=True)
class CouponInput:
    code: str
    discount_kind: str
    discount_value: int
    stackable: bool
    max_redemptions: int | None
    effective_from: date
    effective_to: date | None


@dataclass(frozen=True, slots=True)
class CouponDTO:
    id: uuid.UUID
    code: str
    discount_kind: str
    discount_value: int
    stackable: bool
    max_redemptions: int | None
    is_active: bool
    effective_from: date
    effective_to: date | None


@dataclass(frozen=True, slots=True)
class MedicationPolicyInput:
    product_id: uuid.UUID
    requires_pmc: bool
    max_units_per_cpf: int | None
    window_days: int | None
    source: str
    effective_from: date


@dataclass(frozen=True, slots=True)
class MedicationPolicyDTO:
    id: uuid.UUID
    product_id: uuid.UUID
    version: int
    requires_pmc: bool
    max_units_per_cpf: int | None
    window_days: int | None
    source: str
    effective_from: date


@dataclass(frozen=True, slots=True)
class PublicPriceDTO:
    """Storefront price in the pharmacy's state; checkout always re-prices through a quote."""

    product_id: uuid.UUID
    state: str
    priced_on: date
    base_price: Money
    club_price: Money | None
    pmc: Money | None
    price: Money


@dataclass(frozen=True, slots=True)
class QuoteLineInput:
    product_id: uuid.UUID
    quantity: int


@dataclass(frozen=True, slots=True)
class QuoteLineDTO:
    """Per-item price snapshot that ordering stores; base of partial cancellation (Phase 7)."""

    product_id: uuid.UUID
    quantity: int
    unit_base_price: Money
    unit_pmc: Money | None
    unit_price: Money
    unit_discount: Money
    line_total: Money
    promotion_ids: tuple[uuid.UUID, ...]
    policy_id: uuid.UUID | None
    policy_version: int | None


@dataclass(frozen=True, slots=True)
class PriceQuoteDTO:
    """Server-side price of a set of items for a server-validated delivery state."""

    state: str
    priced_on: date
    coupon_code: str | None
    lines: tuple[QuoteLineDTO, ...]
    subtotal: Money
    discount_total: Money
    total: Money
