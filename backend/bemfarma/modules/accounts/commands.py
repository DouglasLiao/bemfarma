"""State-changing command handlers of the accounts context (lightweight CQRS)."""

import logging
import uuid
from datetime import datetime

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from bemfarma.modules.accounts.dtos import AddressDTO, AddressInput, CustomerDTO, TokenPairDTO
from bemfarma.modules.accounts.exceptions import (
    CpfAlreadyRegisteredError,
    CustomerNotFoundError,
    EmailAlreadyRegisteredError,
    InvalidCpfError,
    InvalidCredentialsError,
    InvalidRegistrationError,
    RefreshTokenInvalidError,
    RefreshTokenReusedError,
    WeakPasswordError,
)
from bemfarma.modules.accounts.mappers import to_address_dto, to_customer_dto
from bemfarma.modules.accounts.models import Address, RefreshToken, User
from bemfarma.modules.accounts.policies import normalize_address
from bemfarma.platform.auth.constants import ACCESS_KIND, REFRESH_KIND
from bemfarma.platform.auth.exceptions import TokenError
from bemfarma.platform.auth.tokens import TokenClaims, decode_token, issue_token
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


# Sessions: login, refresh-token rotation with reuse detection, and logout.


def login(*, email: str, password: str) -> TokenPairDTO:
    """Check the credentials and open a new session (refresh-token family)."""
    user = authenticate(email=email.strip().lower(), password=password)
    if not isinstance(user, User):
        logger.info('accounts.login_failed')
        raise InvalidCredentialsError('Invalid email or password.')
    with transaction.atomic():
        pair = _issue_pair(user, family_id=uuid.uuid4())
    logger.info('accounts.logged_in', extra={'user_id': str(user.id)})
    return pair


def refresh_session(*, refresh_token: str) -> TokenPairDTO:
    """Rotate: revoke the presented refresh token and issue a new pair in the same family."""
    claims = _refresh_claims(refresh_token)
    now = timezone.now()
    with transaction.atomic():
        stored = (
            RefreshToken.objects.select_for_update()
            .select_related('user')
            .filter(id=claims.token_id, user_id=claims.subject)
            .first()
        )
        if stored is None or not stored.user.is_active:
            raise RefreshTokenInvalidError('Unknown refresh token.')
        reused = stored.revoked_at is not None
        if reused:
            _revoke_family(stored.family_id, now)
        else:
            stored.revoked_at = now
            stored.save(update_fields=['revoked_at', 'updated_at'])
            pair = _issue_pair(stored.user, family_id=stored.family_id)
    if reused:
        logger.warning(
            'accounts.refresh_token_reuse_detected',
            extra={'user_id': str(stored.user_id), 'family_id': str(stored.family_id)},
        )
        raise RefreshTokenReusedError('Refresh token was already used; the session was revoked.')
    logger.info('accounts.session_refreshed', extra={'user_id': str(stored.user_id)})
    return pair


def logout(*, refresh_token: str) -> None:
    """Revoke the session that the refresh token belongs to. Repeating it is harmless."""
    claims = _refresh_claims(refresh_token)
    if claims.family_id is None:
        raise RefreshTokenInvalidError('Refresh token has no session family.')
    revoked = _revoke_family(claims.family_id, timezone.now(), user_id=claims.subject)
    logger.info('accounts.logged_out', extra={'user_id': str(claims.subject), 'revoked_tokens': revoked})


def _refresh_claims(refresh_token: str) -> TokenClaims:
    try:
        return decode_token(refresh_token, expected_type=REFRESH_KIND)
    except TokenError as error:
        logger.info('accounts.refresh_token_rejected', extra={'reason': error.code})
        raise RefreshTokenInvalidError('Refresh token rejected.') from error


def _issue_pair(user: User, *, family_id: uuid.UUID) -> TokenPairDTO:
    access = issue_token(subject=user.id, token_type=ACCESS_KIND, ttl=settings.JWT_ACCESS_TOKEN_TTL)
    refresh = issue_token(
        subject=user.id, token_type=REFRESH_KIND, ttl=settings.JWT_REFRESH_TOKEN_TTL, family_id=family_id
    )
    RefreshToken.objects.create(
        id=refresh.claims.token_id, user=user, family_id=family_id, expires_at=refresh.claims.expires_at
    )
    return TokenPairDTO(
        access_token=access.token,
        refresh_token=refresh.token,
        access_expires_at=access.claims.expires_at,
        refresh_expires_at=refresh.claims.expires_at,
    )


def _revoke_family(family_id: uuid.UUID, now: datetime, *, user_id: uuid.UUID | None = None) -> int:
    tokens = RefreshToken.objects.filter(family_id=family_id, revoked_at__isnull=True)
    if user_id is not None:
        tokens = tokens.filter(user_id=user_id)
    return tokens.update(revoked_at=now, updated_at=now)
