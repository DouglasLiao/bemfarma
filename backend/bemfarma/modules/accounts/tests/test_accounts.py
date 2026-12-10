import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from bemfarma.modules.accounts.models import User
from bemfarma.modules.accounts.passwords import verify_password
from bemfarma.modules.accounts.services import (
    AddressInput,
    AddressNotFoundError,
    CpfAlreadyRegisteredError,
    CustomerDTO,
    CustomerNotFoundError,
    EmailAlreadyRegisteredError,
    InvalidAddressError,
    InvalidCpfError,
    WeakPasswordError,
    add_address,
    get_address,
    get_customer,
    list_addresses,
    register_customer,
)
from bemfarma.modules.accounts.tests.constants import (
    INVALID_CPF,
    OTHER_VALID_CPF,
    STRONG_PASSWORD,
    VALID_CPF,
    WEAK_PASSWORD,
)
from bemfarma.platform.database import atomic


def address_input(**overrides: str) -> AddressInput:
    fields = {
        'recipient_name': 'Synthetic Person',
        'postal_code': '01310-100',
        'street': 'Rua Exemplo',
        'number': '100',
        'district': 'Centro',
        'city': 'São Paulo',
        'state': 'sp',
    }
    fields.update(overrides)
    return AddressInput(**fields)


def register(session: Session, email: str = 'Person@Example.com', cpf: str = VALID_CPF) -> CustomerDTO:
    return register_customer(
        session, email=email, password=STRONG_PASSWORD, full_name='  Synthetic   Person ', cpf=cpf
    )


def test_registration_normalizes_input_and_masks_cpf(session: Session) -> None:
    customer = register(session)

    assert (customer.email, customer.full_name, customer.masked_cpf) == (
        'person@example.com',
        'Synthetic Person',
        '***.982.247-**',
    )
    with atomic(session):
        user = session.scalars(select(User).where(User.id == customer.id)).one()
    assert user.cpf == '52998224725'
    assert verify_password(STRONG_PASSWORD, user.password) == (True, None)
    assert get_customer(session, customer_id=customer.id) == customer


def test_registration_rejects_duplicate_email_case_insensitively(session: Session) -> None:
    register(session)

    with pytest.raises(EmailAlreadyRegisteredError):
        register(session, email='PERSON@example.com', cpf=OTHER_VALID_CPF)


def test_registration_rejects_duplicate_cpf(session: Session) -> None:
    register(session)

    with pytest.raises(CpfAlreadyRegisteredError):
        register(session, email='other@example.com', cpf='52998224725')


def test_registration_rejects_invalid_cpf(session: Session) -> None:
    with pytest.raises(InvalidCpfError):
        register(session, cpf=INVALID_CPF)


def test_registration_rejects_weak_passwords(session: Session) -> None:
    with pytest.raises(WeakPasswordError):
        register_customer(
            session, email='weak@example.com', password=WEAK_PASSWORD, full_name='Weak', cpf=VALID_CPF
        )


def test_first_address_becomes_default_and_can_be_replaced(session: Session) -> None:
    customer = register(session)
    first = add_address(session, customer_id=customer.id, address=address_input())
    second = add_address(
        session, customer_id=customer.id, address=address_input(number='200'), make_default=True
    )

    assert first.is_default
    assert first.state == 'SP'
    assert first.postal_code == '01310100'
    addresses = list_addresses(session, customer_id=customer.id)
    assert [(address.id, address.is_default) for address in addresses] == [
        (second.id, True),
        (first.id, False),
    ]


@pytest.mark.parametrize('overrides', [{'state': 'XX'}, {'postal_code': '123'}, {'street': '  '}])
def test_invalid_addresses_are_rejected(session: Session, overrides: dict[str, str]) -> None:
    customer = register(session)

    with pytest.raises(InvalidAddressError):
        add_address(session, customer_id=customer.id, address=address_input(**overrides))


def test_address_of_another_customer_is_not_disclosed(session: Session) -> None:
    owner = register(session)
    other = register(session, email='other@example.com', cpf=OTHER_VALID_CPF)
    address = add_address(session, customer_id=owner.id, address=address_input())

    assert get_address(session, customer_id=owner.id, address_id=address.id) == address
    with pytest.raises(AddressNotFoundError):
        get_address(session, customer_id=other.id, address_id=address.id)


def test_unknown_customer_cannot_receive_addresses(session: Session) -> None:
    with pytest.raises(CustomerNotFoundError):
        add_address(session, customer_id=uuid.uuid4(), address=address_input())
