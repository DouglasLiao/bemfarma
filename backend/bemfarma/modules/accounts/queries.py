"""Side-effect-free query handlers of the accounts context, returning DTOs."""

import uuid

from bemfarma.modules.accounts.dtos import AddressDTO, CustomerDTO
from bemfarma.modules.accounts.exceptions import AddressNotFoundError, CustomerNotFoundError
from bemfarma.modules.accounts.mappers import to_address_dto, to_customer_dto
from bemfarma.modules.accounts.models import Address, User


def get_customer(*, customer_id: uuid.UUID) -> CustomerDTO:
    user = User.objects.filter(id=customer_id, is_active=True).first()
    if user is None:
        raise CustomerNotFoundError(customer_id)
    return to_customer_dto(user)


def list_addresses(*, customer_id: uuid.UUID) -> list[AddressDTO]:
    addresses = Address.objects.filter(user_id=customer_id, user__is_active=True).order_by(
        '-is_default', 'created_at', 'id'
    )
    return [to_address_dto(address) for address in addresses]


def get_address(*, customer_id: uuid.UUID, address_id: uuid.UUID) -> AddressDTO:
    """Return the customer's own address; another customer's address is reported as not found."""
    address = Address.objects.filter(id=address_id, user_id=customer_id, user__is_active=True).first()
    if address is None:
        raise AddressNotFoundError(address_id)
    return to_address_dto(address)
