"""Wiring: concrete implementations behind the pricing interfaces."""

import uuid
from collections.abc import Sequence
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from bemfarma.modules.accounts.services import get_address, is_active_staff, is_active_user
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

    def is_active_user(self, *, user_id: uuid.UUID) -> bool:
        return is_active_user(self.session, user_id=user_id)


class OrmPricingStaffService:
    """Pricing writes backed by the context's own PostgreSQL schema."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def set_product_price(self, *, price: ProductPriceInput) -> ProductPriceDTO:
        return commands.set_product_price(self.session, price=price)

    def create_promotion(self, *, promotion: PromotionInput) -> PromotionDTO:
        return commands.create_promotion(self.session, promotion=promotion)

    def create_coupon(self, *, coupon: CouponInput) -> CouponDTO:
        return commands.create_coupon(self.session, coupon=coupon)

    def record_medication_policy(self, *, policy: MedicationPolicyInput) -> MedicationPolicyDTO:
        return commands.record_medication_policy(self.session, policy=policy)

    def is_active_staff(self, *, user_id: uuid.UUID) -> bool:
        return is_active_staff(self.session, user_id=user_id)


def get_pricing_query_service(session: Session, *, pharmacy_state: str) -> PricingQueryService:
    return OrmPricingQueryService(session, pharmacy_state=pharmacy_state)


def get_pricing_staff_service(session: Session) -> PricingStaffService:
    return OrmPricingStaffService(session)
