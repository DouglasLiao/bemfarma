"""Private persistence models of the pricing context (Phase 2).

Tables live in the `pricing` PostgreSQL schema. `product_id` is a soft link to the catalog
product (ADR 0013); PMC reference data stays in catalog and is read through its public API.
Effective periods are half-open, `effective_from <= date < effective_to`, like catalog's PMC.
"""

import uuid
from datetime import date

from sqlalchemy import CheckConstraint, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from bemfarma.modules.pricing.constants import (
    COUPON_CODE_MAX_LENGTH,
    POLICY_SOURCE_MAX_LENGTH,
    PROMOTION_NAME_MAX_LENGTH,
    SCHEMA,
)
from bemfarma.platform.persistence import Base, TimestampedMixin


class ProductPrice(TimestampedMixin, Base):
    """Base or club price of one product over an effective period."""

    __tablename__ = 'product_price'
    __table_args__ = (
        CheckConstraint('price_cents > 0', name='pricing_product_price_positive'),
        CheckConstraint(
            'effective_to IS NULL OR effective_to > effective_from', name='pricing_product_price_period_valid'
        ),
        Index('pricing_product_price_lookup_idx', 'product_id', 'tier', 'effective_from'),
        {'schema': SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    product_id: Mapped[uuid.UUID] = mapped_column(doc='Soft link to the catalog product.')
    tier: Mapped[str] = mapped_column(String(8), doc='A PriceTier value.')
    price_cents: Mapped[int]
    effective_from: Mapped[date]
    effective_to: Mapped[date | None]
    created_by: Mapped[uuid.UUID] = mapped_column(
        doc='Soft link to the staff user (accounts) who wrote the row.'
    )


class Promotion(TimestampedMixin, Base):
    """Automatic discount on one product over an effective period."""

    __tablename__ = 'promotion'
    __table_args__ = (
        CheckConstraint('discount_value > 0', name='pricing_promotion_value_positive'),
        CheckConstraint(
            'effective_to IS NULL OR effective_to > effective_from', name='pricing_promotion_period_valid'
        ),
        Index('pricing_promotion_lookup_idx', 'product_id', 'is_active', 'effective_from'),
        {'schema': SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(PROMOTION_NAME_MAX_LENGTH))
    product_id: Mapped[uuid.UUID] = mapped_column(doc='Soft link to the catalog product.')
    discount_kind: Mapped[str] = mapped_column(String(16), doc='A DiscountKind value.')
    discount_value: Mapped[int] = mapped_column(doc='Basis points for PERCENT, cents for FIXED_AMOUNT.')
    stackable: Mapped[bool] = mapped_column(default=False, doc='Whether it combines with other discounts.')
    is_active: Mapped[bool] = mapped_column(default=True)
    effective_from: Mapped[date]
    effective_to: Mapped[date | None]
    created_by: Mapped[uuid.UUID] = mapped_column(
        doc='Soft link to the staff user (accounts) who wrote the row.'
    )


class Coupon(TimestampedMixin, Base):
    """Customer-entered discount code. Redemption accounting belongs to checkout (Phase 3)."""

    __tablename__ = 'coupon'
    __table_args__ = (
        CheckConstraint('discount_value > 0', name='pricing_coupon_value_positive'),
        CheckConstraint(
            'max_redemptions IS NULL OR max_redemptions > 0', name='pricing_coupon_max_redemptions_positive'
        ),
        CheckConstraint(
            'effective_to IS NULL OR effective_to > effective_from', name='pricing_coupon_period_valid'
        ),
        UniqueConstraint('code', name='pricing_coupon_code_uq'),
        {'schema': SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(COUPON_CODE_MAX_LENGTH), doc='Stored upper-case.')
    discount_kind: Mapped[str] = mapped_column(String(16), doc='A DiscountKind value.')
    discount_value: Mapped[int] = mapped_column(doc='Basis points for PERCENT, cents for FIXED_AMOUNT.')
    stackable: Mapped[bool] = mapped_column(default=False)
    max_redemptions: Mapped[int | None]
    is_active: Mapped[bool] = mapped_column(default=True)
    effective_from: Mapped[date]
    effective_to: Mapped[date | None]
    created_by: Mapped[uuid.UUID] = mapped_column(
        doc='Soft link to the staff user (accounts) who wrote the row.'
    )


class MedicationPolicy(TimestampedMixin, Base):
    """Versioned, mocked sales policy of one medication (ADR 0008).

    Limits are study parameters with a named source, never invented legal limits. Empty limits
    mean the policy sets none.
    """

    __tablename__ = 'medication_policy'
    __table_args__ = (
        CheckConstraint('version > 0', name='pricing_policy_version_positive'),
        CheckConstraint(
            'max_units_per_cpf IS NULL OR max_units_per_cpf > 0', name='pricing_policy_max_units_positive'
        ),
        CheckConstraint('window_days IS NULL OR window_days > 0', name='pricing_policy_window_positive'),
        UniqueConstraint('product_id', 'version', name='pricing_policy_product_version_uq'),
        Index('pricing_policy_lookup_idx', 'product_id', 'effective_from'),
        {'schema': SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    product_id: Mapped[uuid.UUID] = mapped_column(doc='Soft link to the catalog product.')
    version: Mapped[int]
    requires_pmc: Mapped[bool] = mapped_column(
        default=True, doc='Block sale when no PMC applies (proposal in ADR 0010, pending decision).'
    )
    max_units_per_cpf: Mapped[int | None]
    window_days: Mapped[int | None]
    source: Mapped[str] = mapped_column(String(POLICY_SOURCE_MAX_LENGTH))
    effective_from: Mapped[date]
    created_by: Mapped[uuid.UUID] = mapped_column(
        doc='Soft link to the staff user (accounts) who wrote the row.'
    )
