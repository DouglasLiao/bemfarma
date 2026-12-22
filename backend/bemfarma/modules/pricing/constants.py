"""Constants and enumerations of the pricing context."""

from enum import StrEnum

SCHEMA = 'pricing'

# Effective periods are calendar days in the pharmacy's time zone.
PRICING_TIME_ZONE = 'America/Sao_Paulo'

PROMOTION_NAME_MAX_LENGTH = 200
COUPON_CODE_MAX_LENGTH = 32
POLICY_SOURCE_MAX_LENGTH = 200
# Percent discounts are stored in basis points: 1 000 = 10 %.
BASIS_POINTS_PER_UNIT = 10_000
MAX_QUOTE_LINES = 50
# Largest value of a PostgreSQL INTEGER column; input integers are bounded by it before storage.
INTEGER_COLUMN_MAX = 2**31 - 1


class PriceTier(StrEnum):
    """Which price list a product price belongs to."""

    BASE = 'BASE'
    CLUB = 'CLUB'


class DiscountKind(StrEnum):
    """A percentage (basis points) or a fixed amount (cents) off the unit price."""

    PERCENT = 'PERCENT'
    FIXED_AMOUNT = 'FIXED_AMOUNT'
