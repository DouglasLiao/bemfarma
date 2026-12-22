"""Request validation and response serialization of the pricing HTTP adapter.

Monetary values travel as integer cents with their currency, never as floats.
"""

import uuid
from datetime import date
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationInfo
from pydantic_core import PydanticCustomError

from bemfarma.modules.pricing.constants import (
    BASIS_POINTS_PER_UNIT,
    COUPON_CODE_MAX_LENGTH,
    INTEGER_COLUMN_MAX,
    MAX_QUOTE_LINES,
    POLICY_SOURCE_MAX_LENGTH,
    PROMOTION_NAME_MAX_LENGTH,
    DiscountKind,
    PriceTier,
)


def check_percent_basis_points(value: int, info: ValidationInfo[object]) -> int:
    """A PERCENT discount is at most 100 % (10 000 basis points); FIXED_AMOUNT is in cents."""
    if info.data.get('discount_kind') == DiscountKind.PERCENT and value > BASIS_POINTS_PER_UNIT:
        raise PydanticCustomError(
            'less_than_equal', 'Input should be less than or equal to {le}', {'le': BASIS_POINTS_PER_UNIT}
        )
    return value


def check_period_end(value: date | None, info: ValidationInfo[object]) -> date | None:
    """Effective periods are half-open, so the end must come after the start (models' CHECK)."""
    effective_from = info.data.get('effective_from')
    if value is not None and isinstance(effective_from, date) and value <= effective_from:
        raise PydanticCustomError(
            'greater_than', 'Input should be greater than {gt}', {'gt': effective_from.isoformat()}
        )
    return value


# Input integers are stored in (or multiplied into) INTEGER columns, so they are bounded by it.
PositiveInt = Annotated[int, Field(gt=0, le=INTEGER_COLUMN_MAX)]
DiscountValue = Annotated[PositiveInt, AfterValidator(check_percent_basis_points)]
PeriodEnd = Annotated[date | None, AfterValidator(check_period_end)]
CouponCode = Annotated[str, Field(min_length=1, max_length=COUPON_CODE_MAX_LENGTH)]
InputConfig = ConfigDict(extra='forbid')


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
    model_config = InputConfig

    product_id: uuid.UUID
    quantity: PositiveInt


class QuoteRequestSchema(BaseModel):
    """The pricing state comes from the stored address, never from the client (ADR 0008)."""

    model_config = InputConfig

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
    model_config = InputConfig

    product_id: uuid.UUID
    tier: PriceTier
    price_cents: PositiveInt
    effective_from: date
    effective_to: PeriodEnd = None


class ProductPriceSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID
    tier: str
    price: MoneySchema
    effective_from: date
    effective_to: date | None


class PromotionInputSchema(BaseModel):
    model_config = InputConfig

    name: Annotated[str, Field(min_length=1, max_length=PROMOTION_NAME_MAX_LENGTH)]
    product_id: uuid.UUID
    discount_kind: DiscountKind
    discount_value: DiscountValue
    stackable: bool = False
    effective_from: date
    effective_to: PeriodEnd = None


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
    model_config = InputConfig

    code: CouponCode
    discount_kind: DiscountKind
    discount_value: DiscountValue
    stackable: bool = False
    max_redemptions: PositiveInt | None = None
    effective_from: date
    effective_to: PeriodEnd = None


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
    model_config = InputConfig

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
