"""Public API of the pricing context.

This is the only module other contexts may import. It exposes commands,
queries, and DTOs; it never returns models or open query objects.
"""

from bemfarma.modules.pricing.commands import (
    create_coupon,
    create_promotion,
    record_medication_policy,
    set_product_price,
)
from bemfarma.modules.pricing.constants import DiscountKind, PriceTier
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
    QuoteLineDTO,
    QuoteLineInput,
)
from bemfarma.modules.pricing.exceptions import (
    CouponNotApplicableError,
    DeliveryStateNotEligibleError,
    InvalidQuoteRequestError,
    PmcRequiredError,
    PriceNotFoundError,
    PricingError,
)
from bemfarma.modules.pricing.queries import get_public_price, quote

__all__ = [
    'CouponDTO',
    'CouponInput',
    'CouponNotApplicableError',
    'DeliveryStateNotEligibleError',
    'DiscountKind',
    'InvalidQuoteRequestError',
    'MedicationPolicyDTO',
    'MedicationPolicyInput',
    'PmcRequiredError',
    'PriceNotFoundError',
    'PriceQuoteDTO',
    'PriceTier',
    'PricingError',
    'ProductPriceDTO',
    'ProductPriceInput',
    'PromotionDTO',
    'PromotionInput',
    'PublicPriceDTO',
    'QuoteLineDTO',
    'QuoteLineInput',
    'create_coupon',
    'create_promotion',
    'get_public_price',
    'quote',
    'record_medication_policy',
    'set_product_price',
]
