"""Explicit domain errors of the pricing context, translated at the HTTP boundary."""

import uuid


class PricingError(Exception):
    code = 'error.pricing'


class InvalidProductPriceError(PricingError):
    code = 'error.pricing_invalid_product_price'


class OverlappingPricePeriodError(PricingError):
    code = 'error.pricing_overlapping_price_period'


class InvalidPromotionError(PricingError):
    code = 'error.pricing_invalid_promotion'


class InvalidCouponError(PricingError):
    code = 'error.pricing_invalid_coupon'


class DuplicateCouponError(PricingError):
    code = 'error.pricing_duplicate_coupon'


class CouponNotApplicableError(PricingError):
    """Unknown, inactive, expired, or not combinable with the discounts already applied."""

    code = 'error.pricing_coupon_not_applicable'


class InvalidMedicationPolicyError(PricingError):
    code = 'error.pricing_invalid_medication_policy'


class InvalidQuoteRequestError(PricingError):
    code = 'error.pricing_invalid_quote_request'


class PriceNotFoundError(PricingError):
    """The product has no base price in force on the pricing date."""

    code = 'error.pricing_price_not_found'

    def __init__(self, product_id: uuid.UUID) -> None:
        self.product_id = product_id
        super().__init__(f'Product {product_id} has no price in force.')


class PmcRequiredError(PricingError):
    """The medication's policy requires a PMC and none applies in the state (ADR 0010 proposal)."""

    code = 'error.pricing_pmc_required'

    def __init__(self, product_id: uuid.UUID, state: str) -> None:
        self.product_id = product_id
        self.state = state
        super().__init__(f'Product {product_id} has no applicable PMC in {state}.')


class DeliveryStateNotEligibleError(PricingError):
    """Delivery is accepted only within the pharmacy's registered state (ADR 0008)."""

    code = 'error.pricing_delivery_state_not_eligible'

    def __init__(self, state: str, pharmacy_state: str) -> None:
        self.state = state
        self.pharmacy_state = pharmacy_state
        super().__init__(
            f'Delivery to {state} is not accepted; the pharmacy is registered in {pharmacy_state}.'
        )
