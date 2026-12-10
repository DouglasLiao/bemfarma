"""Money as integer cents. Never use floats for monetary values.

Arithmetic stays in integer cents. Conversions from decimal amounts must be exact, and any
operation that can produce fractions of a cent (rates, splits) says how it rounds.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Self

BRL = 'BRL'
CENTS_PER_UNIT = 100
CURRENCY_CODE_LENGTH = 3


@dataclass(frozen=True, slots=True)
class Money:
    cents: int
    currency: str = BRL

    def __post_init__(self) -> None:
        if isinstance(self.cents, bool) or not isinstance(self.cents, int):
            raise TypeError('Money.cents must be an integer number of cents.')
        if (
            len(self.currency) != CURRENCY_CODE_LENGTH
            or not self.currency.isalpha()
            or not self.currency.isupper()
        ):
            raise ValueError(f'Invalid ISO 4217 currency code: {self.currency!r}.')

    @classmethod
    def zero(cls, currency: str = BRL) -> Self:
        return cls(0, currency)

    @classmethod
    def from_decimal(cls, amount: Decimal | str, currency: str = BRL) -> Self:
        """Build from an exact decimal amount such as `Decimal('12.34')` or `'12.34'`."""
        if isinstance(amount, float):
            raise TypeError('Floats are not accepted for money; use Decimal or str.')
        try:
            value = Decimal(amount)
        except InvalidOperation as error:
            raise ValueError(f'Invalid monetary amount: {amount!r}.') from error
        if not value.is_finite():
            raise ValueError(f'Invalid monetary amount: {amount!r}.')
        cents = value * CENTS_PER_UNIT
        if cents != cents.to_integral_value():
            raise ValueError(f'Amount {amount!r} has fractions of a cent.')
        return cls(int(cents), currency)

    def to_decimal(self) -> Decimal:
        return Decimal(self.cents) / CENTS_PER_UNIT

    @property
    def is_zero(self) -> bool:
        return self.cents == 0

    @property
    def is_negative(self) -> bool:
        return self.cents < 0

    def __add__(self, other: Self) -> Self:
        self._require_same_currency(other)
        return type(self)(self.cents + other.cents, self.currency)

    def __sub__(self, other: Self) -> Self:
        self._require_same_currency(other)
        return type(self)(self.cents - other.cents, self.currency)

    def __neg__(self) -> Self:
        return type(self)(-self.cents, self.currency)

    def __mul__(self, quantity: int) -> Self:
        """Multiply by a whole quantity (for example, unit price times units)."""
        if isinstance(quantity, bool) or not isinstance(quantity, int):
            raise TypeError('Money can only be multiplied by an integer quantity; use apply_rate for rates.')
        return type(self)(self.cents * quantity, self.currency)

    __rmul__ = __mul__

    def __lt__(self, other: Self) -> bool:
        self._require_same_currency(other)
        return self.cents < other.cents

    def __le__(self, other: Self) -> bool:
        self._require_same_currency(other)
        return self.cents <= other.cents

    def __gt__(self, other: Self) -> bool:
        self._require_same_currency(other)
        return self.cents > other.cents

    def __ge__(self, other: Self) -> bool:
        self._require_same_currency(other)
        return self.cents >= other.cents

    def apply_rate(self, rate: Decimal) -> Self:
        """Multiply by a decimal rate (discounts, fees), rounding half up to the nearest cent."""
        if not isinstance(rate, Decimal):
            raise TypeError('Rates must be Decimal values.')
        rounded = (Decimal(self.cents) * rate).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        return type(self)(int(rounded), self.currency)

    def allocate(self, weights: Sequence[int]) -> list[Self]:
        """Split into parts proportional to `weights`, losing no cent (largest remainder method).

        Used to spread shipping or discounts across order items, e.g. on partial cancellation.
        Leftover cents go to the parts with the largest remainders, ties to the earliest part.
        """
        if not weights:
            raise ValueError('At least one weight is required.')
        if [
            weight
            for weight in weights
            if isinstance(weight, bool) or not isinstance(weight, int) or weight < 0
        ]:
            raise ValueError('Weights must be non-negative integers.')
        total_weight = sum(weights)
        if total_weight == 0:
            raise ValueError('At least one weight must be positive.')
        sign = -1 if self.cents < 0 else 1
        magnitude = abs(self.cents)
        shares = [divmod(magnitude * weight, total_weight) for weight in weights]
        parts = [share for share, _ in shares]
        leftover = magnitude - sum(parts)
        by_remainder = sorted(range(len(weights)), key=lambda index: (-shares[index][1], index))
        for index in by_remainder[:leftover]:
            parts[index] += 1
        return [type(self)(sign * part, self.currency) for part in parts]

    def _require_same_currency(self, other: Self) -> None:
        if not isinstance(other, Money):
            raise TypeError(f'Cannot combine Money with {type(other).__name__}.')
        if other.currency != self.currency:
            raise ValueError(f'Cannot combine {self.currency} with {other.currency}.')
