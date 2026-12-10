"""Conversion from private models to public DTOs."""

from bemfarma.modules.accounts.dtos import AddressDTO, CustomerDTO
from bemfarma.modules.accounts.models import Address, User
from bemfarma.shared.brazil import mask_cpf


def to_customer_dto(user: User) -> CustomerDTO:
    return CustomerDTO(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        masked_cpf=mask_cpf(user.cpf) if user.cpf else None,
    )


def to_address_dto(address: Address) -> AddressDTO:
    return AddressDTO(
        id=address.id,
        customer_id=address.user_id,
        recipient_name=address.recipient_name,
        postal_code=address.postal_code,
        street=address.street,
        number=address.number,
        complement=address.complement,
        district=address.district,
        city=address.city,
        state=address.state,
        is_default=address.is_default,
    )
