"""Public API of the accounts context.

This is the only module other contexts may import. It exposes commands,
queries, and DTOs; it never returns models or open query objects.
"""

from bemfarma.modules.accounts.commands import (
    add_address,
    create_staff_user,
    login,
    logout,
    refresh_session,
    register_customer,
)
from bemfarma.modules.accounts.dtos import AddressDTO, AddressInput, CustomerDTO, TokenPairDTO
from bemfarma.modules.accounts.exceptions import (
    AccountsError,
    AddressNotFoundError,
    CpfAlreadyRegisteredError,
    CustomerNotFoundError,
    EmailAlreadyRegisteredError,
    InvalidAddressError,
    InvalidCpfError,
    InvalidCredentialsError,
    InvalidRegistrationError,
    RefreshTokenInvalidError,
    RefreshTokenReusedError,
    WeakPasswordError,
)
from bemfarma.modules.accounts.queries import (
    get_address,
    get_customer,
    is_active_staff,
    is_active_user,
    list_addresses,
)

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
    'InvalidCredentialsError',
    'InvalidCpfError',
    'InvalidRegistrationError',
    'RefreshTokenInvalidError',
    'RefreshTokenReusedError',
    'TokenPairDTO',
    'WeakPasswordError',
    'add_address',
    'create_staff_user',
    'get_address',
    'get_customer',
    'is_active_staff',
    'is_active_user',
    'list_addresses',
    'login',
    'logout',
    'refresh_session',
    'register_customer',
]
