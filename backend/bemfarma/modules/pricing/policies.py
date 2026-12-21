"""Pure pricing policies: delivery-state eligibility, PMC cap, and discount stacking (Phase 2)."""

from collections.abc import Sequence
from dataclasses import dataclass

from bemfarma.shared.money import Money


@dataclass(frozen=True, slots=True)
class Discount:
    """One candidate discount on a unit price, from a promotion or a coupon."""

    kind: str
    value: int
    stackable: bool


def ensure_delivery_state(state: str, *, pharmacy_state: str) -> None:
    """Raise `DeliveryStateNotEligibleError` unless `state` is the pharmacy's state (ADR 0008).

    Phase 2 skeleton.
    """
    raise NotImplementedError('pricing.ensure_delivery_state is part of the Phase 2 skeleton.')


def cap_at_pmc(unit_price: Money, pmc: Money | None) -> Money:
    """The unit price never exceeds the PMC in force; without a PMC the price is unchanged.

    Phase 2 skeleton. Whether a missing PMC blocks the sale is decided by the medication policy.
    """
    raise NotImplementedError('pricing.cap_at_pmc is part of the Phase 2 skeleton.')


def apply_discounts(unit_price: Money, discounts: Sequence[Discount]) -> Money:
    """Unit discount after stacking rules: the best non-stackable discount, or all stackable ones.

    Phase 2 skeleton. Percentages round half up to the cent (`Money` rates); the result never
    makes the unit price negative.
    """
    raise NotImplementedError('pricing.apply_discounts is part of the Phase 2 skeleton.')
