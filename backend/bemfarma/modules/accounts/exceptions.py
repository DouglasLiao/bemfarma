"""Explicit domain errors of the accounts context, translated at the HTTP boundary."""

import uuid


class AccountsError(Exception):
    code = 'error.accounts'


class InvalidRegistrationError(AccountsError):
    code = 'error.accounts_invalid_registration'


class InvalidCpfError(AccountsError):
    code = 'error.accounts_invalid_cpf'


class InvalidAddressError(AccountsError):
    code = 'error.accounts_invalid_address'


class WeakPasswordError(AccountsError):
    code = 'error.accounts_weak_password'

    def __init__(self, reasons: list[str]) -> None:
        self.reasons = reasons
        super().__init__('Password does not meet the configured validators.')


class EmailAlreadyRegisteredError(AccountsError):
    code = 'error.accounts_email_already_registered'


class CpfAlreadyRegisteredError(AccountsError):
    code = 'error.accounts_cpf_already_registered'


class CustomerNotFoundError(AccountsError):
    code = 'error.accounts_customer_not_found'

    def __init__(self, customer_id: uuid.UUID) -> None:
        self.customer_id = customer_id
        super().__init__(f'Customer {customer_id} does not exist or is inactive.')


class AddressNotFoundError(AccountsError):
    """Also raised when the address belongs to another customer, to avoid disclosing it."""

    code = 'error.accounts_address_not_found'

    def __init__(self, address_id: uuid.UUID) -> None:
        self.address_id = address_id
        super().__init__(f'Address {address_id} was not found for this customer.')


class InvalidCredentialsError(AccountsError):
    """Unknown email, wrong password, or inactive account: deliberately indistinguishable."""

    code = 'error.accounts_invalid_credentials'


class RefreshTokenInvalidError(AccountsError):
    """Malformed, expired, revoked by logout, or unknown refresh token."""

    code = 'error.accounts_refresh_token_invalid'


class RefreshTokenReusedError(AccountsError):
    """A rotated refresh token was presented again; its whole session family is now revoked."""

    code = 'error.accounts_refresh_token_reused'
