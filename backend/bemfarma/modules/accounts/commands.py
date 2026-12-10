"""State-changing command handlers of the accounts context (lightweight CQRS)."""

import logging
import uuid

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from bemfarma.modules.accounts.dtos import AddressDTO, AddressInput, CustomerDTO
from bemfarma.modules.accounts.exceptions import (
    CpfAlreadyRegisteredError,
    CustomerNotFoundError,
    EmailAlreadyRegisteredError,
    InvalidCpfError,
    InvalidRegistrationError,
    WeakPasswordError,
)
from bemfarma.modules.accounts.mappers import to_address_dto, to_customer_dto
from bemfarma.modules.accounts.models import Address, User
from bemfarma.modules.accounts.policies import normalize_address
from bemfarma.shared.brazil import is_valid_cpf, only_digits

logger = logging.getLogger(__name__)


def register_customer(*, email: str, password: str, full_name: str, cpf: str) -> CustomerDTO:
    """Create an active customer account identified by email, with a validated CPF."""
    normalized_email = email.strip().lower()
    normalized_name = ' '.join(full_name.split())
    cpf_digits = only_digits(cpf)
    if not normalized_email or not normalized_name:
        raise InvalidRegistrationError('Email and full name are required.')
    if not is_valid_cpf(cpf_digits):
        raise InvalidCpfError('CPF check digits are invalid.')

    user = User(email=normalized_email, full_name=normalized_name, cpf=cpf_digits)
    try:
        validate_password(password, user)
    except ValidationError as error:
        raise WeakPasswordError(list(error.messages)) from error
    user.set_password(password)

    try:
        with transaction.atomic():
            user.save(force_insert=True)
    except IntegrityError as error:
        if User.objects.filter(email=normalized_email).exists():
            raise EmailAlreadyRegisteredError('Email is already registered.') from error
        if User.objects.filter(cpf=cpf_digits).exists():
            raise CpfAlreadyRegisteredError('CPF is already registered.') from error
        raise

    logger.info('accounts.customer_registered', extra={'customer_id': str(user.id)})
    return to_customer_dto(user)


def add_address(*, customer_id: uuid.UUID, address: AddressInput, make_default: bool = False) -> AddressDTO:
    """Add a delivery address. The first address, or one marked `make_default`, becomes the default."""
    fields = normalize_address(address)
    with transaction.atomic():
        user = User.objects.select_for_update().filter(id=customer_id, is_active=True).first()
        if user is None:
            raise CustomerNotFoundError(customer_id)
        has_default = Address.objects.filter(user=user, is_default=True).exists()
        is_default = make_default or not has_default
        if is_default and has_default:
            Address.objects.filter(user=user, is_default=True).update(is_default=False)
        created = Address.objects.create(user=user, is_default=is_default, **fields)

    logger.info(
        'accounts.address_added',
        extra={'customer_id': str(customer_id), 'address_id': str(created.id)},
    )
    return to_address_dto(created)
