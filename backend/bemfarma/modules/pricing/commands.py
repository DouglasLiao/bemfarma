"""State-changing command handlers of the pricing context (lightweight CQRS). Phase 2 skeleton."""

import uuid

from sqlalchemy.orm import Session

from bemfarma.modules.pricing.dtos import (
    CouponDTO,
    CouponInput,
    MedicationPolicyDTO,
    MedicationPolicyInput,
    ProductPriceDTO,
    ProductPriceInput,
    PromotionDTO,
    PromotionInput,
)


def set_product_price(
    session: Session, *, price: ProductPriceInput, created_by: uuid.UUID
) -> ProductPriceDTO:
    """Record a base or club price period; periods of the same tier must not overlap.

    Validates that the product exists through `catalog.services.get_product`. `created_by` is the
    staff member who wrote the row (a soft link to accounts, ADR 0003).
    """
    raise NotImplementedError('pricing.set_product_price is part of the Phase 2 skeleton.')


def create_promotion(session: Session, *, promotion: PromotionInput, created_by: uuid.UUID) -> PromotionDTO:
    raise NotImplementedError('pricing.create_promotion is part of the Phase 2 skeleton.')


def create_coupon(session: Session, *, coupon: CouponInput, created_by: uuid.UUID) -> CouponDTO:
    raise NotImplementedError('pricing.create_coupon is part of the Phase 2 skeleton.')


def record_medication_policy(
    session: Session, *, policy: MedicationPolicyInput, created_by: uuid.UUID
) -> MedicationPolicyDTO:
    """Store the next version of a medication's mocked policy; earlier versions stay for snapshots."""
    raise NotImplementedError('pricing.record_medication_policy is part of the Phase 2 skeleton.')
