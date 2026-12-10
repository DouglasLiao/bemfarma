"""State-changing command handlers of the accounts context (lightweight CQRS)."""

import logging
import uuid
from datetime import datetime

from sqlalchemy import exists, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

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
from bemfarma.modules.accounts.passwords import hash_password, spend_verification_time, verify_password
from bemfarma.modules.accounts.policies import normalize_address, password_problems
from bemfarma.platform.auth.constants import ACCESS_KIND, REFRESH_KIND
from bemfarma.platform.auth.exceptions import TokenError
from bemfarma.platform.auth.tokens import TokenClaims, TokenSettings, decode_token, issue_token
from bemfarma.platform.database import affected_rows, atomic
from bemfarma.platform.persistence import utc_now
from bemfarma.shared.brazil import is_valid_cpf, only_digits

logger = logging.getLogger(__name__)


def register_customer(
    session: Session, *, email: str, password: str, full_name: str, cpf: str
) -> CustomerDTO:
    """Create an active customer account identified by email, with a validated CPF."""
    normalized_email = email.strip().lower()
    normalized_name = ' '.join(full_name.split())
    cpf_digits = only_digits(cpf)
    if not normalized_email or not normalized_name:
        raise InvalidRegistrationError('Email and full name are required.')
    if not is_valid_cpf(cpf_digits):
        raise InvalidCpfError('CPF check digits are invalid.')
    problems = password_problems(password, email=normalized_email, full_name=normalized_name)
    if problems:
        raise WeakPasswordError(problems)

    user = User(
        email=normalized_email, full_name=normalized_name, cpf=cpf_digits, password=hash_password(password)
    )
    try:
        with atomic(session):
            session.add(user)
            session.flush()
    except IntegrityError as error:
        with atomic(session):
            email_taken = session.execute(select(exists().where(User.email == normalized_email))).scalar_one()
            cpf_taken = session.execute(select(exists().where(User.cpf == cpf_digits))).scalar_one()
        if email_taken:
            raise EmailAlreadyRegisteredError('Email is already registered.') from error
        if cpf_taken:
            raise CpfAlreadyRegisteredError('CPF is already registered.') from error
        raise

    logger.info('accounts.customer_registered', extra={'customer_id': str(user.id)})
    return to_customer_dto(user)


def create_staff_user(session: Session, *, email: str, password: str, full_name: str) -> CustomerDTO:
    """Create an active staff member (no CPF), for the staff tools such as /docs-diagram."""
    normalized_email = email.strip().lower()
    normalized_name = ' '.join(full_name.split())
    if not normalized_email or not normalized_name:
        raise InvalidRegistrationError('Email and full name are required.')
    problems = password_problems(password, email=normalized_email, full_name=normalized_name)
    if problems:
        raise WeakPasswordError(problems)
    user = User(
        email=normalized_email,
        full_name=normalized_name,
        cpf='',
        password=hash_password(password),
        is_staff=True,
    )
    try:
        with atomic(session):
            session.add(user)
            session.flush()
    except IntegrityError as error:
        raise EmailAlreadyRegisteredError('Email is already registered.') from error
    logger.info('accounts.staff_user_created', extra={'user_id': str(user.id)})
    return to_customer_dto(user)


def add_address(
    session: Session, *, customer_id: uuid.UUID, address: AddressInput, make_default: bool = False
) -> AddressDTO:
    """Add a delivery address. The first address, or one marked `make_default`, becomes the default."""
    fields = normalize_address(address)
    with atomic(session):
        locked = session.execute(
            select(User.id).where(User.id == customer_id, User.is_active.is_(True)).with_for_update()
        ).scalar_one_or_none()
        if locked is None:
            raise CustomerNotFoundError(customer_id)
        current_default = Address.user_id == customer_id, Address.is_default.is_(True)
        has_default = session.execute(select(exists().where(*current_default))).scalar_one()
        is_default = make_default or not has_default
        if is_default and has_default:
            session.execute(update(Address).where(*current_default).values(is_default=False))
        created = Address(user_id=customer_id, is_default=is_default, **fields)
        session.add(created)
        session.flush()

    logger.info(
        'accounts.address_added',
        extra={'customer_id': str(customer_id), 'address_id': str(created.id)},
    )
    return to_address_dto(created)


# Sessions: login, refresh-token rotation with reuse detection, and logout.


def login(session: Session, *, email: str, password: str, tokens: TokenSettings) -> TokenPairDTO:
    """Check the credentials and open a new session (refresh-token family).

    Unknown emails, wrong passwords, and inactive accounts fail the same way. A legacy Django
    hash is rewritten to Argon2 on the first successful login.
    """
    with atomic(session):
        user = session.scalars(
            select(User).where(User.email == email.strip().lower()).with_for_update()
        ).first()
        if user is None:
            spend_verification_time(password)
            matches, upgraded_hash = False, None
        else:
            matches, upgraded_hash = verify_password(password, user.password)
        if user is None or not matches or not user.is_active:
            logger.info('accounts.login_failed')
            raise InvalidCredentialsError('Invalid email or password.')
        if upgraded_hash is not None:
            user.password = upgraded_hash
        user.last_login = utc_now()
        pair = _issue_pair(session, user.id, family_id=uuid.uuid4(), tokens=tokens)
    logger.info('accounts.logged_in', extra={'user_id': str(user.id)})
    return pair


def refresh_session(session: Session, *, refresh_token: str, tokens: TokenSettings) -> TokenPairDTO:
    """Rotate: revoke the presented refresh token and issue a new pair in the same family."""
    claims = _refresh_claims(refresh_token, tokens)
    now = utc_now()
    with atomic(session):
        row = session.execute(
            select(RefreshToken, User.is_active)
            .join(User, User.id == RefreshToken.user_id)
            .where(RefreshToken.id == claims.token_id, RefreshToken.user_id == claims.subject)
            .with_for_update(of=RefreshToken)
        ).first()
        if row is None or not row.is_active:
            raise RefreshTokenInvalidError('Unknown refresh token.')
        stored = row.RefreshToken
        reused = stored.revoked_at is not None
        if reused:
            _revoke_family(session, stored.family_id, now)
        else:
            stored.revoked_at = now
            pair = _issue_pair(session, stored.user_id, family_id=stored.family_id, tokens=tokens)
    if reused:
        logger.warning(
            'accounts.refresh_token_reuse_detected',
            extra={'user_id': str(stored.user_id), 'family_id': str(stored.family_id)},
        )
        raise RefreshTokenReusedError('Refresh token was already used; the session was revoked.')
    logger.info('accounts.session_refreshed', extra={'user_id': str(stored.user_id)})
    return pair


def logout(session: Session, *, refresh_token: str, tokens: TokenSettings) -> None:
    """Revoke the session that the refresh token belongs to. Repeating it is harmless."""
    claims = _refresh_claims(refresh_token, tokens)
    if claims.family_id is None:
        raise RefreshTokenInvalidError('Refresh token has no session family.')
    with atomic(session):
        revoked = _revoke_family(session, claims.family_id, utc_now(), user_id=claims.subject)
    logger.info('accounts.logged_out', extra={'user_id': str(claims.subject), 'revoked_tokens': revoked})


def _refresh_claims(refresh_token: str, tokens: TokenSettings) -> TokenClaims:
    try:
        return decode_token(refresh_token, expected_type=REFRESH_KIND, signing_key=tokens.signing_key)
    except TokenError as error:
        logger.info('accounts.refresh_token_rejected', extra={'reason': error.code})
        raise RefreshTokenInvalidError('Refresh token rejected.') from error


def _issue_pair(
    session: Session, user_id: uuid.UUID, *, family_id: uuid.UUID, tokens: TokenSettings
) -> TokenPairDTO:
    access = issue_token(
        signing_key=tokens.signing_key, subject=user_id, token_type=ACCESS_KIND, ttl=tokens.access_ttl
    )
    refresh = issue_token(
        signing_key=tokens.signing_key,
        subject=user_id,
        token_type=REFRESH_KIND,
        ttl=tokens.refresh_ttl,
        family_id=family_id,
    )
    session.add(
        RefreshToken(
            id=refresh.claims.token_id,
            user_id=user_id,
            family_id=family_id,
            expires_at=refresh.claims.expires_at,
        )
    )
    session.flush()
    return TokenPairDTO(
        access_token=access.token,
        refresh_token=refresh.token,
        access_expires_at=access.claims.expires_at,
        refresh_expires_at=refresh.claims.expires_at,
    )


def _revoke_family(
    session: Session, family_id: uuid.UUID, now: datetime, *, user_id: uuid.UUID | None = None
) -> int:
    statement = update(RefreshToken).where(
        RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None)
    )
    if user_id is not None:
        statement = statement.where(RefreshToken.user_id == user_id)
    return affected_rows(
        session.execute(
            statement.values(revoked_at=now, updated_at=now).execution_options(synchronize_session=False)
        )
    )
