import uuid

import pytest

from bemfarma.modules.inventory.dtos import ReservationRequestLine
from bemfarma.modules.inventory.exceptions import InsufficientStockError, InvalidReservationRequestError
from bemfarma.modules.inventory.policies import (
    BatchAllocation,
    BatchAvailability,
    allocate_fefo,
    consolidate_quantities,
)
from bemfarma.modules.inventory.tests.constants import SKU_A, SKU_B


def test_consolidation_sums_lines_per_sku_in_lock_order() -> None:
    lines = [
        ReservationRequestLine(SKU_B, 1),
        ReservationRequestLine(SKU_A, 2),
        ReservationRequestLine(SKU_B, 3),
    ]

    assert list(consolidate_quantities(lines).items()) == [(SKU_A, 2), (SKU_B, 4)]


@pytest.mark.parametrize('quantity', [0, -1])
def test_consolidation_rejects_non_positive_quantities(quantity: int) -> None:
    with pytest.raises(InvalidReservationRequestError):
        consolidate_quantities([ReservationRequestLine(SKU_A, quantity)])


def test_consolidation_rejects_empty_requests() -> None:
    with pytest.raises(InvalidReservationRequestError):
        consolidate_quantities([])


def test_fefo_allocates_from_earliest_batches_first() -> None:
    first, second, third = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    batches = [
        BatchAvailability(first, SKU_A, 2),
        BatchAvailability(second, SKU_A, 0),
        BatchAvailability(third, SKU_A, 5),
    ]

    assert allocate_fefo(SKU_A, 4, batches) == [
        BatchAllocation(first, SKU_A, 2),
        BatchAllocation(third, SKU_A, 2),
    ]


def test_fefo_reports_shortage_with_available_quantity() -> None:
    batches = [BatchAvailability(uuid.uuid4(), SKU_A, 1), BatchAvailability(uuid.uuid4(), SKU_A, 2)]

    with pytest.raises(InsufficientStockError) as raised:
        allocate_fefo(SKU_A, 4, batches)

    assert (raised.value.requested, raised.value.available) == (4, 3)
