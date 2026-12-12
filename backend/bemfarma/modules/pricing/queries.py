"""Side-effect-free query handlers of the pricing context, returning DTOs. Phase 2 skeleton."""

import uuid
from collections.abc import Sequence
from datetime import date

from sqlalchemy.orm import Session

from bemfarma.modules.pricing.dtos import PriceQuoteDTO, PublicPriceDTO, QuoteLineInput


def get_public_price(
    session: Session, *, product_id: uuid.UUID, pharmacy_state: str, on_date: date
) -> PublicPriceDTO:
    """Storefront price in the pharmacy's state: base price capped by the PMC, plus the club price.

    Informational only: checkout always re-prices through `quote`.
    """
    raise NotImplementedError('pricing.get_public_price is part of the Phase 2 skeleton.')


def quote(
    session: Session,
    *,
    lines: Sequence[QuoteLineInput],
    state: str,
    pharmacy_state: str,
    on_date: date,
    coupon_code: str | None,
    club_member: bool,
) -> PriceQuoteDTO:
    """Price items for a delivery state that the caller derived from a server-validated address.

    Planned behavior: reject states other than the pharmacy's, read the PMC through
    `catalog.services.get_applicable_pmc`, apply the medication policy in force (blocking a
    missing PMC when it requires one), cap at the PMC, stack promotions and the coupon, and return
    per-line snapshots with the policy version used. Callers re-quote whenever the address changes.
    """
    raise NotImplementedError('pricing.quote is part of the Phase 2 skeleton.')
