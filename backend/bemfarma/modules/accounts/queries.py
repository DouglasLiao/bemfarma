"""Side-effect-free query handlers of the accounts context, returning DTOs."""

import uuid

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from bemfarma.modules.accounts.dtos import AddressDTO, CustomerDTO
from bemfarma.modules.accounts.exceptions import AddressNotFoundError, CustomerNotFoundError
from bemfarma.modules.accounts.mappers import to_address_dto, to_customer_dto
from bemfarma.modules.accounts.models import Address, User
from bemfarma.platform.database import atomic


def get_customer(session: Session, *, customer_id: uuid.UUID) -> CustomerDTO:
    with atomic(session):
        user = session.scalars(select(User).where(User.id == customer_id, User.is_active.is_(True))).first()
    if user is None:
        raise CustomerNotFoundError(customer_id)
    return to_customer_dto(user)


def list_addresses(session: Session, *, customer_id: uuid.UUID) -> list[AddressDTO]:
    with atomic(session):
        addresses = session.scalars(
            select(Address)
            .join(User, User.id == Address.user_id)
            .where(Address.user_id == customer_id, User.is_active.is_(True))
            .order_by(Address.is_default.desc(), Address.created_at, Address.id)
        ).all()
    return [to_address_dto(address) for address in addresses]


def get_address(session: Session, *, customer_id: uuid.UUID, address_id: uuid.UUID) -> AddressDTO:
    """Return the customer's own address; another customer's address is reported as not found."""
    with atomic(session):
        address = session.scalars(
            select(Address)
            .join(User, User.id == Address.user_id)
            .where(Address.id == address_id, Address.user_id == customer_id, User.is_active.is_(True))
        ).first()
    if address is None:
        raise AddressNotFoundError(address_id)
    return to_address_dto(address)


def is_active_user(session: Session, *, user_id: uuid.UUID) -> bool:
    """Whether an access token's subject may still use the API."""
    with atomic(session):
        return session.execute(
            select(exists().where(User.id == user_id, User.is_active.is_(True)))
        ).scalar_one()


def is_active_staff(session: Session, *, user_id: uuid.UUID) -> bool:
    """Whether the user may open the staff tools (such as /docs-diagram)."""
    with atomic(session):
        return session.execute(
            select(exists().where(User.id == user_id, User.is_active.is_(True), User.is_staff.is_(True)))
        ).scalar_one()
