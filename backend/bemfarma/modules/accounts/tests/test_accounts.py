import uuid

import pytest

from bemfarma.modules.accounts.models import User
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

pytestmark = pytest.mark.django_db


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


def register(email: str = 'Person@Example.test', cpf: str = VALID_CPF) -> CustomerDTO:
    return register_customer(
        email=email, password=STRONG_PASSWORD, full_name='  Synthetic   Person ', cpf=cpf
    )


def test_registration_normalizes_input_and_masks_cpf() -> None:
    customer = register()

    assert (customer.email, customer.full_name, customer.masked_cpf) == (
        'person@example.test',
        'Synthetic Person',
        '***.982.247-**',
    )
    user = User.objects.get(id=customer.id)
    assert user.cpf == '52998224725'
    assert user.check_password(STRONG_PASSWORD)
    assert get_customer(customer_id=customer.id) == customer


def test_registration_rejects_duplicate_email_case_insensitively() -> None:
    register()

    with pytest.raises(EmailAlreadyRegisteredError):
        register(email='PERSON@example.test', cpf=OTHER_VALID_CPF)


def test_registration_rejects_duplicate_cpf() -> None:
    register()

    with pytest.raises(CpfAlreadyRegisteredError):
        register(email='other@example.test', cpf='52998224725')


def test_registration_rejects_invalid_cpf() -> None:
    with pytest.raises(InvalidCpfError):
        register(cpf=INVALID_CPF)


def test_registration_rejects_weak_passwords() -> None:
    with pytest.raises(WeakPasswordError):
        register_customer(email='weak@example.test', password=WEAK_PASSWORD, full_name='Weak', cpf=VALID_CPF)


def test_first_address_becomes_default_and_can_be_replaced() -> None:
    customer = register()
    first = add_address(customer_id=customer.id, address=address_input())
    second = add_address(customer_id=customer.id, address=address_input(number='200'), make_default=True)

    assert first.is_default
    assert first.state == 'SP'
    assert first.postal_code == '01310100'
    addresses = list_addresses(customer_id=customer.id)
    assert [(address.id, address.is_default) for address in addresses] == [
        (second.id, True),
        (first.id, False),
    ]


@pytest.mark.parametrize('overrides', [{'state': 'XX'}, {'postal_code': '123'}, {'street': '  '}])
def test_invalid_addresses_are_rejected(overrides: dict[str, str]) -> None:
    customer = register()

    with pytest.raises(InvalidAddressError):
        add_address(customer_id=customer.id, address=address_input(**overrides))


def test_address_of_another_customer_is_not_disclosed() -> None:
    owner = register()
    other = register(email='other@example.test', cpf=OTHER_VALID_CPF)
    address = add_address(customer_id=owner.id, address=address_input())

    assert get_address(customer_id=owner.id, address_id=address.id) == address
    with pytest.raises(AddressNotFoundError):
        get_address(customer_id=other.id, address_id=address.id)


def test_unknown_customer_cannot_receive_addresses() -> None:
    with pytest.raises(CustomerNotFoundError):
        add_address(customer_id=uuid.uuid4(), address=address_input())
