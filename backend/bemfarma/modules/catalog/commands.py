"""State-changing command handlers of the catalog context (lightweight CQRS)."""

import logging
import uuid
from datetime import date

from sqlalchemy import Select, exists, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from bemfarma.modules.catalog.dtos import PmcDTO, ProductDTO, ProductInput
from bemfarma.modules.catalog.exceptions import (
    DuplicateProductError,
    OverlappingPmcPeriodError,
    ProductNotFoundError,
)
from bemfarma.modules.catalog.mappers import to_pmc_dto, to_product_dto
from bemfarma.modules.catalog.models import PmcEntry, Product
from bemfarma.modules.catalog.policies import normalize_product, validate_pmc
from bemfarma.platform.database import atomic

logger = logging.getLogger(__name__)


def create_product(session: Session, *, product: ProductInput) -> ProductDTO:
    fields = normalize_product(product)
    created = Product(**fields)
    try:
        with atomic(session):
            session.add(created)
            session.flush()
    except IntegrityError as error:
        raise DuplicateProductError('SKU code or EAN is already registered.') from error
    logger.info('catalog.product_created', extra={'product_id': str(created.id)})
    return to_product_dto(created)


def _overlapping_pmc_entries(
    product_id: uuid.UUID, state: str, effective_from: date, effective_to: date | None
) -> Select[PmcEntry]:
    """Entries for the same product and state whose half-open period `[from, to)` overlaps the new one."""
    entries = select(PmcEntry).where(
        PmcEntry.product_id == product_id,
        PmcEntry.state == state,
        or_(PmcEntry.effective_to.is_(None), PmcEntry.effective_to > effective_from),
    )
    if effective_to is not None:
        entries = entries.where(PmcEntry.effective_from < effective_to)
    return entries


def record_pmc(
    session: Session,
    *,
    product_id: uuid.UUID,
    state: str,
    max_price_cents: int,
    source: str,
    effective_from: date,
    effective_to: date | None = None,
) -> PmcDTO:
    """Record a PMC for one product and state; periods for the same pair must not overlap.

    The product row is locked first, so concurrent recordings for one product are serialized
    and the overlap check cannot race.
    """
    normalized_state = validate_pmc(
        state=state,
        max_price_cents=max_price_cents,
        source=source,
        effective_from=effective_from,
        effective_to=effective_to,
    )
    with atomic(session):
        locked = session.execute(
            select(Product.id).where(Product.id == product_id).with_for_update()
        ).scalar_one_or_none()
        if locked is None:
            raise ProductNotFoundError(product_id)
        overlapping = _overlapping_pmc_entries(product_id, normalized_state, effective_from, effective_to)
        if session.execute(select(exists(overlapping))).scalar_one():
            raise OverlappingPmcPeriodError(
                f'PMC period overlaps an existing entry for product {product_id} in {normalized_state}.'
            )
        entry = PmcEntry(
            product_id=product_id,
            state=normalized_state,
            max_price_cents=max_price_cents,
            source=source.strip(),
            effective_from=effective_from,
            effective_to=effective_to,
        )
        session.add(entry)
        session.flush()
    logger.info(
        'catalog.pmc_recorded',
        extra={'product_id': str(product_id), 'state': normalized_state, 'pmc_id': str(entry.id)},
    )
    return to_pmc_dto(entry)
