"""Shared constants for pricing tests. All values are synthetic."""

import uuid

STAFF_EMAIL = 'pricing-staff@example.com'
CUSTOMER_EMAIL = 'pricing-customer@example.com'
CUSTOMER_CPF = '529.982.247-25'
TEST_PASSWORD = 'synthetic-Passw0rd-2027'
TEST_NAME = 'Synthetic Person'

PRODUCT_ID = uuid.UUID('00000000-0000-0000-0000-0000000000a1')
ADDRESS_ID = uuid.UUID('00000000-0000-0000-0000-0000000000b1')
PRICE_CENTS = 1990
DISCOUNT_BASIS_POINTS = 1000
PERCENT_OVER_LIMIT = 10_001
FIXED_DISCOUNT_CENTS = 20_000
OVERSIZED_INTEGER = 2**31
EFFECTIVE_FROM = '2027-01-01'
EFFECTIVE_BEFORE_START = '2026-12-31'
PHARMACY_STATE = 'SP'
COUPON_CODE = 'SYNTH10'
POLICY_SOURCE = 'Synthetic study scenario'

PUBLIC_PRICE_URL = '/api/v1/pricing/products/{product_id}/'
QUOTES_URL = '/api/v1/pricing/quotes/'
PRICES_URL = '/api/v1/pricing/prices/'
PROMOTIONS_URL = '/api/v1/pricing/promotions/'
COUPONS_URL = '/api/v1/pricing/coupons/'
POLICIES_URL = '/api/v1/pricing/medication-policies/'
LOGIN_URL = '/api/v1/accounts/auth/login/'
