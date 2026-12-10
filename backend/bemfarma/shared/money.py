"""Money as integer cents. Never use floats for monetary values."""

from dataclasses import dataclass

BRL = 'BRL'


@dataclass(frozen=True, slots=True)
class Money:
    cents: int
    currency: str = BRL

    def __post_init__(self) -> None:
        if isinstance(self.cents, bool) or not isinstance(self.cents, int):
            raise TypeError('Money.cents must be an integer number of cents.')
        if len(self.currency) != 3 or not self.currency.isupper():
            raise ValueError(f'Invalid ISO 4217 currency code: {self.currency!r}.')

    def __add__(self, other: 'Money') -> 'Money':
        self._require_same_currency(other)
        return Money(self.cents + other.cents, self.currency)

    def __sub__(self, other: 'Money') -> 'Money':
        self._require_same_currency(other)
        return Money(self.cents - other.cents, self.currency)

    def _require_same_currency(self, other: 'Money') -> None:
        if other.currency != self.currency:
            raise ValueError(f'Cannot combine {self.currency} with {other.currency}.')
