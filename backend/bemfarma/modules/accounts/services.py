"""Public API of the accounts context.

This is the only module other contexts may import. It exposes commands,
queries, and DTOs; it never returns models or lazy QuerySets.
"""

from bemfarma.modules.accounts.commands import add_address, register_customer
from bemfarma.modules.accounts.dtos import AddressDTO, AddressInput, CustomerDTO
from bemfarma.modules.accounts.exceptions import (
    AccountsError,
    AddressNotFoundError,
    CpfAlreadyRegisteredError,
    CustomerNotFoundError,
    EmailAlreadyRegisteredError,
    InvalidAddressError,
    InvalidCpfError,
    InvalidRegistrationError,
    WeakPasswordError,
)
from bemfarma.modules.accounts.queries import get_address, get_customer, list_addresses

__all__ = [
    'AccountsError',
    'AddressDTO',
    'AddressInput',
    'AddressNotFoundError',
    'CpfAlreadyRegisteredError',
    'CustomerDTO',
    'CustomerNotFoundError',
    'EmailAlreadyRegisteredError',
    'InvalidAddressError',
    'InvalidCpfError',
    'InvalidRegistrationError',
    'WeakPasswordError',
    'add_address',
    'get_address',
    'get_customer',
    'list_addresses',
    'register_customer',
]
