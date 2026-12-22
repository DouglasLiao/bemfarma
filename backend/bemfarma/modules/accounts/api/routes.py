"""Accounts routes: validate input, call the injected service, translate domain exceptions to HTTP."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from bemfarma.modules.accounts.api import codes
from bemfarma.modules.accounts.api.schemas import (
    AddressInputSchema,
    AddressListSchema,
    AddressSchema,
    CustomerSchema,
    LoginSchema,
    RefreshTokenSchema,
    RegisterSchema,
    TokenPairSchema,
)
from bemfarma.modules.accounts.commands import login_identifier_digest
from bemfarma.modules.accounts.dependencies import get_accounts_service
from bemfarma.modules.accounts.dtos import AddressInput
from bemfarma.modules.accounts.exceptions import (
    CustomerNotFoundError,
    InvalidAddressError,
    InvalidCpfError,
    InvalidCredentialsError,
    InvalidRegistrationError,
    RefreshTokenInvalidError,
    RefreshTokenReusedError,
    RegistrationConflictError,
    WeakPasswordError,
)
from bemfarma.modules.accounts.interfaces import AccountsService
from bemfarma.platform.auth.dependencies import AuthenticatedSubject, get_token_settings
from bemfarma.platform.auth.tokens import TokenSettings
from bemfarma.platform.http.dependencies import get_session
from bemfarma.platform.http.exceptions import HttpError
from bemfarma.platform.http.rate_limit import enforce_rate_limit, rate_limited
from bemfarma.platform.http.responses import success_response

logger = logging.getLogger(__name__)


def accounts_service(
    session: Annotated[Session, Depends(get_session)],
    tokens: Annotated[TokenSettings, Depends(get_token_settings)],
) -> AccountsService:
    return get_accounts_service(session, tokens)


Accounts = Annotated[AccountsService, Depends(accounts_service)]

router = APIRouter(prefix='/accounts', tags=['accounts'])
# Public credential endpoints, rate limited per client to slow down guessing.
auth_router = APIRouter(dependencies=[Depends(rate_limited(codes.AUTH_THROTTLE_SCOPE))])


@auth_router.post('/register/', name='accounts:register')
def register(body: RegisterSchema, service: Accounts) -> JSONResponse:
    try:
        customer = service.register_customer(
            email=body.email, password=body.password, full_name=body.full_name, cpf=body.cpf
        )
    except (InvalidRegistrationError, InvalidCpfError, WeakPasswordError) as error:
        logger.warning('accounts.registration_rejected', extra={'reason': error.code})
        raise HttpError(status.HTTP_400_BAD_REQUEST, error.code) from error
    except RegistrationConflictError as error:
        logger.warning('accounts.registration_conflict', extra={'reason': error.code})
        raise HttpError(status.HTTP_409_CONFLICT, error.code) from error
    logger.info('accounts.customer_registered_via_api', extra={'customer_id': str(customer.id)})
    return success_response(
        codes.CUSTOMER_REGISTERED,
        CustomerSchema.model_validate(customer),
        http_status=status.HTTP_201_CREATED,
    )


@auth_router.post('/auth/login/', name='accounts:login')
def login(
    request: Request,
    body: LoginSchema,
    service: Accounts,
    token_settings: Annotated[TokenSettings, Depends(get_token_settings)],
) -> JSONResponse:
    # Second budget per account, so guesses spread over many addresses (or funnelled through one
    # shared proxy address) are still capped; the key holds a keyed digest, never the email.
    enforce_rate_limit(
        request,
        codes.LOGIN_ACCOUNT_THROTTLE_SCOPE,
        login_identifier_digest(body.email, tokens=token_settings),
    )
    try:
        tokens = service.login(email=body.email, password=body.password)
    except InvalidCredentialsError as error:
        logger.warning('accounts.login_rejected')
        raise HttpError(status.HTTP_401_UNAUTHORIZED, error.code) from error
    logger.info('accounts.login_succeeded')
    return success_response(
        codes.LOGGED_IN, TokenPairSchema.model_validate(tokens), http_status=status.HTTP_200_OK
    )


@auth_router.post('/auth/refresh/', name='accounts:refresh')
def refresh(body: RefreshTokenSchema, service: Accounts) -> JSONResponse:
    try:
        tokens = service.refresh_session(refresh_token=body.refresh_token)
    except (RefreshTokenInvalidError, RefreshTokenReusedError) as error:
        logger.warning('accounts.refresh_rejected', extra={'reason': error.code})
        raise HttpError(status.HTTP_401_UNAUTHORIZED, error.code) from error
    logger.info('accounts.refresh_succeeded')
    return success_response(
        codes.SESSION_REFRESHED, TokenPairSchema.model_validate(tokens), http_status=status.HTTP_200_OK
    )


@auth_router.post('/auth/logout/', name='accounts:logout')
def logout(body: RefreshTokenSchema, service: Accounts) -> JSONResponse:
    try:
        service.logout(refresh_token=body.refresh_token)
    except RefreshTokenInvalidError as error:
        logger.warning('accounts.logout_rejected', extra={'reason': error.code})
        raise HttpError(status.HTTP_401_UNAUTHORIZED, error.code) from error
    logger.info('accounts.logout_succeeded')
    return success_response(codes.LOGGED_OUT, {}, http_status=status.HTTP_200_OK)


@router.get('/me/', name='accounts:profile')
def profile(customer_id: AuthenticatedSubject, service: Accounts) -> JSONResponse:
    try:
        customer = service.get_customer(customer_id=customer_id)
    except CustomerNotFoundError as error:
        logger.warning('accounts.profile_not_found', extra={'customer_id': str(customer_id)})
        raise HttpError(status.HTTP_404_NOT_FOUND, error.code) from error
    logger.info('accounts.profile_retrieved', extra={'customer_id': str(customer_id)})
    return success_response(
        codes.PROFILE_RETRIEVED, CustomerSchema.model_validate(customer), http_status=status.HTTP_200_OK
    )


@router.get('/me/addresses/', name='accounts:address-list')
def list_addresses(customer_id: AuthenticatedSubject, service: Accounts) -> JSONResponse:
    addresses = service.list_addresses(customer_id=customer_id)
    logger.info('accounts.addresses_listed', extra={'customer_id': str(customer_id), 'count': len(addresses)})
    body = AddressListSchema(results=[AddressSchema.model_validate(address) for address in addresses])
    return success_response(codes.ADDRESSES_LISTED, body, http_status=status.HTTP_200_OK)


@router.post('/me/addresses/', name='accounts:address-add')
def add_address(
    customer_id: AuthenticatedSubject, body: AddressInputSchema, service: Accounts
) -> JSONResponse:
    address_input = AddressInput(
        recipient_name=body.recipient_name,
        postal_code=body.postal_code,
        street=body.street,
        number=body.number,
        complement=body.complement,
        district=body.district,
        city=body.city,
        state=body.state,
    )
    try:
        address = service.add_address(
            customer_id=customer_id, address=address_input, make_default=body.make_default
        )
    except InvalidAddressError as error:
        logger.warning('accounts.address_rejected', extra={'customer_id': str(customer_id)})
        raise HttpError(status.HTTP_400_BAD_REQUEST, error.code) from error
    except CustomerNotFoundError as error:
        logger.warning('accounts.address_customer_not_found', extra={'customer_id': str(customer_id)})
        raise HttpError(status.HTTP_404_NOT_FOUND, error.code) from error
    logger.info(
        'accounts.address_added', extra={'customer_id': str(customer_id), 'address_id': str(address.id)}
    )
    return success_response(
        codes.ADDRESS_ADDED, AddressSchema.model_validate(address), http_status=status.HTTP_201_CREATED
    )


router.include_router(auth_router)
