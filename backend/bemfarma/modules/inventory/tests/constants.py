"""Shared constants for inventory tests. All values are synthetic."""

import uuid
from datetime import date, timedelta

DELIVERY_DATE = date(2027, 1, 15)

SKU_A = uuid.UUID('00000000-0000-0000-0000-00000000000a')
SKU_B = uuid.UUID('00000000-0000-0000-0000-00000000000b')

BARRIER_TIMEOUT_SECONDS = 10
RESULT_TIMEOUT_SECONDS = 30

RESERVATION_TTL = timedelta(minutes=15)

STAFF_EMAIL = 'inventory-staff@example.com'
CUSTOMER_EMAIL = 'inventory-customer@example.com'
CUSTOMER_CPF = '529.982.247-25'
TEST_PASSWORD = 'synthetic-Passw0rd-2027'
TEST_NAME = 'Synthetic Person'
BATCH_CODE = 'LOT-SYN-001'
BATCH_EXPIRY = date(2027, 6, 30)
RECEIPT_QUANTITY = 12
IDEMPOTENCY_KEY = uuid.UUID('00000000-0000-0000-0000-0000000000f1')
STOCK_ITEM_ID = uuid.UUID('00000000-0000-0000-0000-0000000000c1')
MOVEMENT_ID = uuid.UUID('00000000-0000-0000-0000-0000000000d1')

RECEIPTS_URL = '/api/v1/inventory/receipts/'
BATCHES_URL = '/api/v1/inventory/batches/'
ADJUSTMENT_URL = '/api/v1/inventory/batches/{stock_item_id}/adjustments/'
AVAILABILITY_URL = '/api/v1/inventory/skus/{sku_id}/availability/'
LOGIN_URL = '/api/v1/accounts/auth/login/'
