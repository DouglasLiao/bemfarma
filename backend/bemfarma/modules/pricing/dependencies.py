"""Wiring: concrete implementations behind the pricing interfaces."""

import uuid
from collections.abc import Sequence
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from bemfarma.modules.accounts.services import get_address
from bemfarma.modules.pricing import commands, queries
from bemfarma.modules.pricing.constants import PRICING_TIME_ZONE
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
from bemfarma.modules.pricing.interfaces import PricingQueryService, PricingStaffService


def pricing_date() -> date:
    """Prices, PMC, and policies are effective per calendar day in the pharmacy's time zone."""
    return datetime.now(ZoneInfo(PRICING_TIME_ZONE)).date()


class OrmPricingQueryService:
    """Pricing reads; the delivery state always comes from the customer's stored address."""

    def __init__(self, session: Session, *, pharmacy_state: str) -> None:
        self.session = session
        self.pharmacy_state = pharmacy_state

    def get_public_price(self, *, product_id: uuid.UUID) -> PublicPriceDTO:
        return queries.get_public_price(
            self.session,
            product_id=product_id,
            pharmacy_state=self.pharmacy_state,
            on_date=pricing_date(),
        )

    def quote_for_address(
        self,
        *,
        customer_id: uuid.UUID,
        address_id: uuid.UUID,
        lines: Sequence[QuoteLineInput],
        coupon_code: str | None,
    ) -> PriceQuoteDTO:
        address = get_address(self.session, customer_id=customer_id, address_id=address_id)
        return queries.quote(
            self.session,
            lines=lines,
            state=address.state,
            pharmacy_state=self.pharmacy_state,
            on_date=pricing_date(),
            coupon_code=coupon_code,
            club_member=False,
        )


class OrmPricingStaffService:
    """Pricing writes backed by the context's own PostgreSQL schema."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def set_product_price(self, *, price: ProductPriceInput, created_by: uuid.UUID) -> ProductPriceDTO:
        return commands.set_product_price(self.session, price=price, created_by=created_by)

    def create_promotion(self, *, promotion: PromotionInput, created_by: uuid.UUID) -> PromotionDTO:
        return commands.create_promotion(self.session, promotion=promotion, created_by=created_by)

    def create_coupon(self, *, coupon: CouponInput, created_by: uuid.UUID) -> CouponDTO:
        return commands.create_coupon(self.session, coupon=coupon, created_by=created_by)

    def record_medication_policy(
        self, *, policy: MedicationPolicyInput, created_by: uuid.UUID
    ) -> MedicationPolicyDTO:
        return commands.record_medication_policy(self.session, policy=policy, created_by=created_by)


def get_pricing_query_service(session: Session, *, pharmacy_state: str) -> PricingQueryService:
    return OrmPricingQueryService(session, pharmacy_state=pharmacy_state)


def get_pricing_staff_service(session: Session) -> PricingStaffService:
    return OrmPricingStaffService(session)
