"""DRF views: validate input, call the injected service, translate domain exceptions to HTTP."""

import logging
from dataclasses import asdict

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from bemfarma.modules.accounts.api import codes
from bemfarma.modules.accounts.api.serializers import (
    AddressInputSerializer,
    AddressSerializer,
    CustomerSerializer,
    LoginSerializer,
    RefreshTokenSerializer,
    RegisterSerializer,
    TokenPairSerializer,
)
from bemfarma.modules.accounts.dependencies import get_accounts_service
from bemfarma.modules.accounts.dtos import AddressInput
from bemfarma.modules.accounts.exceptions import (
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
from bemfarma.platform.auth.authentication import authenticated_subject
from bemfarma.platform.http.drf.responses import success_response
from bemfarma.platform.http.exceptions import HttpError

logger = logging.getLogger(__name__)


class AuthThrottledView(APIView):
    """Public credential endpoints, rate limited per client to slow down guessing."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = codes.AUTH_THROTTLE_SCOPE


class RegisterView(AuthThrottledView):
    def post(self, request: Request) -> Response:
        body = RegisterSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        service = get_accounts_service()
        try:
            customer = service.register_customer(**body.validated_data)
        except (InvalidRegistrationError, InvalidCpfError, WeakPasswordError) as error:
            logger.warning('accounts.registration_rejected', extra={'reason': error.code})
            raise HttpError(status.HTTP_400_BAD_REQUEST, error.code) from error
        except (EmailAlreadyRegisteredError, CpfAlreadyRegisteredError) as error:
            logger.warning('accounts.registration_conflict', extra={'reason': error.code})
            raise HttpError(status.HTTP_409_CONFLICT, error.code) from error
        logger.info('accounts.customer_registered_via_api', extra={'customer_id': str(customer.id)})
        return success_response(
            codes.CUSTOMER_REGISTERED,
            CustomerSerializer(asdict(customer)).data,
            http_status=status.HTTP_201_CREATED,
        )


class LoginView(AuthThrottledView):
    def post(self, request: Request) -> Response:
        body = LoginSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        service = get_accounts_service()
        try:
            tokens = service.login(**body.validated_data)
        except InvalidCredentialsError as error:
            logger.warning('accounts.login_rejected')
            raise HttpError(status.HTTP_401_UNAUTHORIZED, error.code) from error
        logger.info('accounts.login_succeeded')
        return success_response(
            codes.LOGGED_IN, TokenPairSerializer(asdict(tokens)).data, http_status=status.HTTP_200_OK
        )


class RefreshView(AuthThrottledView):
    def post(self, request: Request) -> Response:
        body = RefreshTokenSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        service = get_accounts_service()
        try:
            tokens = service.refresh_session(**body.validated_data)
        except (RefreshTokenInvalidError, RefreshTokenReusedError) as error:
            logger.warning('accounts.refresh_rejected', extra={'reason': error.code})
            raise HttpError(status.HTTP_401_UNAUTHORIZED, error.code) from error
        logger.info('accounts.refresh_succeeded')
        return success_response(
            codes.SESSION_REFRESHED, TokenPairSerializer(asdict(tokens)).data, http_status=status.HTTP_200_OK
        )


class LogoutView(AuthThrottledView):
    def post(self, request: Request) -> Response:
        body = RefreshTokenSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        service = get_accounts_service()
        try:
            service.logout(**body.validated_data)
        except RefreshTokenInvalidError as error:
            logger.warning('accounts.logout_rejected', extra={'reason': error.code})
            raise HttpError(status.HTTP_401_UNAUTHORIZED, error.code) from error
        logger.info('accounts.logout_succeeded')
        return success_response(codes.LOGGED_OUT, {}, http_status=status.HTTP_200_OK)


class ProfileView(APIView):
    def get(self, request: Request) -> Response:
        customer_id = authenticated_subject(request)
        service = get_accounts_service()
        try:
            customer = service.get_customer(customer_id=customer_id)
        except CustomerNotFoundError as error:
            logger.warning('accounts.profile_not_found', extra={'customer_id': str(customer_id)})
            raise HttpError(status.HTTP_404_NOT_FOUND, error.code) from error
        logger.info('accounts.profile_retrieved', extra={'customer_id': str(customer_id)})
        return success_response(
            codes.PROFILE_RETRIEVED, CustomerSerializer(asdict(customer)).data, http_status=status.HTTP_200_OK
        )


class AddressListView(APIView):
    def get(self, request: Request) -> Response:
        customer_id = authenticated_subject(request)
        addresses = get_accounts_service().list_addresses(customer_id=customer_id)
        logger.info(
            'accounts.addresses_listed', extra={'customer_id': str(customer_id), 'count': len(addresses)}
        )
        return success_response(
            codes.ADDRESSES_LISTED,
            {'results': [AddressSerializer(asdict(address)).data for address in addresses]},
            http_status=status.HTTP_200_OK,
        )

    def post(self, request: Request) -> Response:
        customer_id = authenticated_subject(request)
        body = AddressInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        fields = dict(body.validated_data)
        make_default = bool(fields.pop('make_default'))
        address_input = AddressInput(**{name: str(value) for name, value in fields.items()})
        service = get_accounts_service()
        try:
            address = service.add_address(
                customer_id=customer_id, address=address_input, make_default=make_default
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
            codes.ADDRESS_ADDED, AddressSerializer(asdict(address)).data, http_status=status.HTTP_201_CREATED
        )
