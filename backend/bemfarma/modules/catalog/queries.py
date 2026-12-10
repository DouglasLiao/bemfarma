"""Side-effect-free query handlers of the catalog context, returning DTOs."""

import uuid
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from bemfarma.modules.catalog.constants import MAX_PAGE_SIZE
from bemfarma.modules.catalog.dtos import PmcDTO, ProductDTO, ProductPage
from bemfarma.modules.catalog.exceptions import ProductNotFoundError
from bemfarma.modules.catalog.mappers import to_pmc_dto, to_product_dto
from bemfarma.modules.catalog.models import PmcEntry, Product
from bemfarma.platform.database import atomic


def get_product(session: Session, *, product_id: uuid.UUID, active_only: bool = True) -> ProductDTO:
    statement = select(Product).where(Product.id == product_id)
    if active_only:
        statement = statement.where(Product.is_active.is_(True))
    with atomic(session):
        product = session.scalars(statement).first()
    if product is None:
        raise ProductNotFoundError(product_id)
    return to_product_dto(product)


def list_active_products(session: Session, *, limit: int, offset: int) -> ProductPage:
    bounded_limit = max(1, min(limit, MAX_PAGE_SIZE))
    bounded_offset = max(0, offset)
    active = Product.is_active.is_(True)
    with atomic(session):
        products = session.scalars(
            select(Product)
            .where(active)
            .order_by(Product.name, Product.id)
            .offset(bounded_offset)
            .limit(bounded_limit)
        ).all()
        total = session.execute(select(func.count()).select_from(Product).where(active)).scalar_one()
    items = tuple(to_product_dto(product) for product in products)
    return ProductPage(items=items, total=total, limit=bounded_limit, offset=bounded_offset)


def get_applicable_pmc(
    session: Session, *, product_id: uuid.UUID, state: str, on_date: date
) -> PmcDTO | None:
    """Return the PMC in force for the product and state on `on_date`, or None if none applies."""
    with atomic(session):
        entry = session.scalars(
            select(PmcEntry)
            .where(
                PmcEntry.product_id == product_id,
                PmcEntry.state == state.strip().upper(),
                PmcEntry.effective_from <= on_date,
                or_(PmcEntry.effective_to.is_(None), PmcEntry.effective_to > on_date),
            )
            .order_by(PmcEntry.effective_from.desc())
        ).first()
    return to_pmc_dto(entry) if entry is not None else None
