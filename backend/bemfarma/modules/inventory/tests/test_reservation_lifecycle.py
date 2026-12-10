import uuid
from datetime import date, timedelta
from typing import Protocol

import pytest
from django.utils import timezone

from bemfarma.modules.inventory.models import Reservation, ReservationStatus, StockItem
from bemfarma.modules.inventory.services import (
    ReservationDTO,
    ReservationExpiredError,
    ReservationNotActiveError,
    ReservationNotFoundError,
    ReservationRequestLine,
    consume_reservation,
    expire_reservations,
    release_reservation,
    reserve,
)
from bemfarma.modules.inventory.tests.constants import DELIVERY_DATE
from bemfarma.modules.inventory.tests.factories import create_batch

pytestmark = pytest.mark.django_db


class ReservationTransition(Protocol):
    def __call__(self, *, reservation_id: uuid.UUID) -> ReservationDTO: ...


def reserve_units(batch: StockItem, quantity: int) -> ReservationDTO:
    return reserve(
        order_id=uuid.uuid4(),
        lines=[ReservationRequestLine(batch.sku_id, quantity)],
        minimum_expiry_date=DELIVERY_DATE,
    )


def make_overdue(reservation: ReservationDTO) -> None:
    Reservation.objects.filter(id=reservation.id).update(expires_at=timezone.now() - timedelta(seconds=1))


def stock(batch: StockItem) -> tuple[int, int]:
    batch.refresh_from_db()
    return batch.quantity_on_hand, batch.quantity_reserved


def test_release_returns_reserved_units() -> None:
    batch = create_batch(sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    reservation = reserve_units(batch, 3)

    released = release_reservation(reservation_id=reservation.id)

    assert released.status == ReservationStatus.RELEASED
    assert stock(batch) == (5, 0)


def test_consume_deducts_on_hand_and_reserved() -> None:
    batch = create_batch(sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    reservation = reserve_units(batch, 3)

    consumed = consume_reservation(reservation_id=reservation.id)

    assert consumed.status == ReservationStatus.CONSUMED
    assert stock(batch) == (2, 0)


def test_consume_spanning_batches_deducts_each_allocation() -> None:
    sku_id = uuid.uuid4()
    early = create_batch(sku_id=sku_id, expires_at=date(2027, 3, 31), quantity_on_hand=2)
    late = create_batch(sku_id=sku_id, expires_at=date(2027, 9, 30), quantity_on_hand=4)
    reservation = reserve_units(early, 3)

    consume_reservation(reservation_id=reservation.id)

    assert (stock(early), stock(late)) == ((0, 0), (3, 0))


@pytest.mark.parametrize('first', [release_reservation, consume_reservation])
@pytest.mark.parametrize('second', [release_reservation, consume_reservation])
def test_terminal_reservations_cannot_transition_again(
    first: ReservationTransition, second: ReservationTransition
) -> None:
    batch = create_batch(sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    reservation = reserve_units(batch, 2)
    first(reservation_id=reservation.id)
    stock_after_first = stock(batch)

    with pytest.raises(ReservationNotActiveError):
        second(reservation_id=reservation.id)

    assert stock(batch) == stock_after_first


def test_overdue_reservation_cannot_be_consumed_even_before_the_worker_runs() -> None:
    batch = create_batch(sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    reservation = reserve_units(batch, 2)
    make_overdue(reservation)

    with pytest.raises(ReservationExpiredError):
        consume_reservation(reservation_id=reservation.id)

    assert stock(batch) == (5, 2)
    assert Reservation.objects.get(id=reservation.id).status == ReservationStatus.ACTIVE


def test_expire_releases_only_overdue_active_reservations() -> None:
    batch = create_batch(sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=10)
    overdue = reserve_units(batch, 2)
    current = reserve_units(batch, 3)
    already_consumed = reserve_units(batch, 1)
    consume_reservation(reservation_id=already_consumed.id)
    make_overdue(overdue)
    Reservation.objects.filter(id=already_consumed.id).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )

    assert expire_reservations() == 1

    statuses = dict(Reservation.objects.values_list('id', 'status'))
    assert statuses == {
        overdue.id: ReservationStatus.EXPIRED,
        current.id: ReservationStatus.ACTIVE,
        already_consumed.id: ReservationStatus.CONSUMED,
    }
    assert stock(batch) == (9, 3)
    assert expire_reservations() == 0


def test_expire_respects_batch_size() -> None:
    batch = create_batch(sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=10)
    for _ in range(3):
        make_overdue(reserve_units(batch, 1))

    assert expire_reservations(batch_size=2) == 2
    assert expire_reservations(batch_size=2) == 1
    assert stock(batch) == (10, 0)


def test_unknown_reservation_is_reported() -> None:
    with pytest.raises(ReservationNotFoundError):
        release_reservation(reservation_id=uuid.uuid4())


def test_transitions_are_logged_with_opaque_identifiers(caplog: pytest.LogCaptureFixture) -> None:
    batch = create_batch(sku_id=uuid.uuid4(), expires_at=date(2027, 6, 30), quantity_on_hand=5)
    reservation = reserve_units(batch, 1)

    with caplog.at_level('INFO', logger='bemfarma.modules.inventory'):
        release_reservation(reservation_id=reservation.id)

    record = next(r for r in caplog.records if r.getMessage() == 'inventory.reservation_transitioned')
    assert (record.__dict__['reservation_id'], record.__dict__['status']) == (
        str(reservation.id),
        ReservationStatus.RELEASED.value,
    )
