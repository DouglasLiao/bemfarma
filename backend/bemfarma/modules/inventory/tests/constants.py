"""Shared constants for inventory tests. All values are synthetic."""

import uuid
from datetime import date, timedelta

DELIVERY_DATE = date(2027, 1, 15)

SKU_A = uuid.UUID('00000000-0000-0000-0000-00000000000a')
SKU_B = uuid.UUID('00000000-0000-0000-0000-00000000000b')

BARRIER_TIMEOUT_SECONDS = 10
RESULT_TIMEOUT_SECONDS = 30

RESERVATION_TTL = timedelta(minutes=15)
