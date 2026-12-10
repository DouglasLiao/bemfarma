from decimal import Decimal

import pytest

from bemfarma.shared.money import Money


def test_money_is_built_exactly_from_decimal_amounts() -> None:
    assert Money.from_decimal('12.34') == Money(1234)
    assert Money.from_decimal(Decimal('0.10')) == Money(10)
    assert Money(1234).to_decimal() == Decimal('12.34')


@pytest.mark.parametrize('amount', ['12.345', 'abc', 'NaN', 'Infinity'])
def test_money_rejects_sub_cent_or_invalid_amounts(amount: str) -> None:
    with pytest.raises(ValueError):
        Money.from_decimal(amount)


def test_money_rejects_floats_and_bad_currencies() -> None:
    with pytest.raises(TypeError):
        Money.from_decimal(0.1)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        Money(100, 'brl')
    with pytest.raises(ValueError):
        Money(100, 'R$1')


def test_money_multiplies_by_whole_quantities_and_compares_in_one_currency() -> None:
    assert Money(1290) * 3 == 3 * Money(1290) == Money(3870)
    assert Money(100) < Money(101) <= Money(101)
    assert -Money(5) == Money(-5)
    assert Money.zero().is_zero and Money(-1).is_negative
    with pytest.raises(TypeError):
        Money(100) * Decimal('1.5')  # type: ignore[operator]
    with pytest.raises(ValueError):
        assert Money(1) < Money(2, 'USD')


@pytest.mark.parametrize(
    ('cents', 'rate', 'expected'),
    [
        (1000, Decimal('0.15'), 150),
        (999, Decimal('0.5'), 500),
        (-999, Decimal('0.5'), -500),
        (1, Decimal('0.4'), 0),
    ],
)
def test_rates_round_half_up_to_the_cent(cents: int, rate: Decimal, expected: int) -> None:
    assert Money(cents).apply_rate(rate) == Money(expected)


@pytest.mark.parametrize(
    ('cents', 'weights', 'expected'),
    [
        (1000, [1, 1, 1], [334, 333, 333]),
        (100, [3, 1], [75, 25]),
        (5, [1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 1, 0]),
        (-1000, [1, 1, 1], [-334, -333, -333]),
        (999, [0, 2, 1], [0, 666, 333]),
    ],
)
def test_allocation_keeps_every_cent(cents: int, weights: list[int], expected: list[int]) -> None:
    parts = Money(cents).allocate(weights)

    assert [part.cents for part in parts] == expected
    assert sum(part.cents for part in parts) == cents


@pytest.mark.parametrize('weights', [[], [0, 0], [-1, 2]])
def test_allocation_rejects_invalid_weights(weights: list[int]) -> None:
    with pytest.raises(ValueError):
        Money(100).allocate(weights)
