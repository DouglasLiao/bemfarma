"""Contracts that the pricing HTTP adapter depends on (dependency inversion)."""

import uuid
from collections.abc import Sequence
from typing import Protocol

from bemfarma.modules.pricing.dtos import (
    CouponDTO,
    CouponInput,
    MedicationPolicyDTO,
    MedicationPolicyInput,
    PriceQuoteDTO,
    ProductPriceDTO,
    ProductPriceInput,
    PromotionDTO,
    PromotionInput,
    PublicPriceDTO,
    QuoteLineInput,
)


class PricingQueryService(Protocol):
    """Storefront prices and customer quotes (Phase 2)."""

    def get_public_price(self, *, product_id: uuid.UUID) -> PublicPriceDTO: ...

    def quote_for_address(
        self,
        *,
        customer_id: uuid.UUID,
        address_id: uuid.UUID,
        lines: Sequence[QuoteLineInput],
        coupon_code: str | None,
    ) -> PriceQuoteDTO: ...

    def is_active_user(self, *, user_id: uuid.UUID) -> bool: ...


class PricingStaffService(Protocol):
    """Owner-operated price lists, promotions, coupons, and medication policies (Phase 2)."""

    def set_product_price(self, *, price: ProductPriceInput) -> ProductPriceDTO: ...

    def create_promotion(self, *, promotion: PromotionInput) -> PromotionDTO: ...

    def create_coupon(self, *, coupon: CouponInput) -> CouponDTO: ...

    def record_medication_policy(self, *, policy: MedicationPolicyInput) -> MedicationPolicyDTO: ...

    def is_active_staff(self, *, user_id: uuid.UUID) -> bool: ...
