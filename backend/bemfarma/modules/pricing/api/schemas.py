"""Request validation and response serialization of the pricing HTTP adapter.

Monetary values travel as integer cents with their currency, never as floats.
"""

import uuid
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from bemfarma.modules.pricing.constants import (
    COUPON_CODE_MAX_LENGTH,
    MAX_QUOTE_LINES,
    POLICY_SOURCE_MAX_LENGTH,
    PROMOTION_NAME_MAX_LENGTH,
    DiscountKind,
    PriceTier,
)

PositiveInt = Annotated[int, Field(gt=0)]
CouponCode = Annotated[str, Field(min_length=1, max_length=COUPON_CODE_MAX_LENGTH)]


class MoneySchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cents: int
    currency: str


class PublicPriceSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: uuid.UUID
    state: str
    priced_on: date
    base_price: MoneySchema
    club_price: MoneySchema | None
    pmc: MoneySchema | None
    price: MoneySchema


class QuoteLineRequestSchema(BaseModel):
    product_id: uuid.UUID
    quantity: PositiveInt


class QuoteRequestSchema(BaseModel):
    """The pricing state comes from the stored address, never from the client (ADR 0008)."""

    address_id: uuid.UUID
    lines: Annotated[list[QuoteLineRequestSchema], Field(min_length=1, max_length=MAX_QUOTE_LINES)]
    coupon_code: CouponCode | None = None


class QuoteLineSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: uuid.UUID
    quantity: int
    unit_base_price: MoneySchema
    unit_pmc: MoneySchema | None
    unit_price: MoneySchema
    unit_discount: MoneySchema
    line_total: MoneySchema
    promotion_ids: list[uuid.UUID]
    policy_version: int | None


class PriceQuoteSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    state: str
    priced_on: date
    coupon_code: str | None
    lines: list[QuoteLineSchema]
    subtotal: MoneySchema
    discount_total: MoneySchema
    total: MoneySchema


class ProductPriceInputSchema(BaseModel):
    product_id: uuid.UUID
    tier: PriceTier
    price_cents: PositiveInt
    effective_from: date
    effective_to: date | None = None


class ProductPriceSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID
    tier: str
    price: MoneySchema
    effective_from: date
    effective_to: date | None


class PromotionInputSchema(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=PROMOTION_NAME_MAX_LENGTH)]
    product_id: uuid.UUID
    discount_kind: DiscountKind
    discount_value: PositiveInt
    stackable: bool = False
    effective_from: date
    effective_to: date | None = None


class PromotionSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    product_id: uuid.UUID
    discount_kind: str
    discount_value: int
    stackable: bool
    is_active: bool
    effective_from: date
    effective_to: date | None


class CouponInputSchema(BaseModel):
    code: CouponCode
    discount_kind: DiscountKind
    discount_value: PositiveInt
    stackable: bool = False
    max_redemptions: PositiveInt | None = None
    effective_from: date
    effective_to: date | None = None


class CouponSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    discount_kind: str
    discount_value: int
    stackable: bool
    max_redemptions: int | None
    is_active: bool
    effective_from: date
    effective_to: date | None


class MedicationPolicyInputSchema(BaseModel):
    product_id: uuid.UUID
    requires_pmc: bool = True
    max_units_per_cpf: PositiveInt | None = None
    window_days: PositiveInt | None = None
    source: Annotated[str, Field(min_length=1, max_length=POLICY_SOURCE_MAX_LENGTH)]
    effective_from: date


class MedicationPolicySchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID
    version: int
    requires_pmc: bool
    max_units_per_cpf: int | None
    window_days: int | None
    source: str
    effective_from: date
