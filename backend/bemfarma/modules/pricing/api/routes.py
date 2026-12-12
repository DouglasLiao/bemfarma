"""Pricing routes (Phase 2): public storefront price, customer quotes, and staff price management.

Validate input, call the injected service, translate domain exceptions to HTTP. The services are a
skeleton for now: their commands and queries raise `NotImplementedError`, answered as 501.
"""

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from bemfarma.modules.accounts.services import AddressNotFoundError
from bemfarma.modules.catalog.services import ProductNotFoundError
from bemfarma.modules.pricing.api import codes
from bemfarma.modules.pricing.api.schemas import (
    CouponInputSchema,
    CouponSchema,
    MedicationPolicyInputSchema,
    MedicationPolicySchema,
    PriceQuoteSchema,
    ProductPriceInputSchema,
    ProductPriceSchema,
    PromotionInputSchema,
    PromotionSchema,
    PublicPriceSchema,
    QuoteRequestSchema,
)
from bemfarma.modules.pricing.dependencies import get_pricing_query_service, get_pricing_staff_service
from bemfarma.modules.pricing.dtos import (
    CouponInput,
    MedicationPolicyInput,
    ProductPriceInput,
    PromotionInput,
    QuoteLineInput,
)
from bemfarma.modules.pricing.exceptions import (
    CouponNotApplicableError,
    DeliveryStateNotEligibleError,
    DuplicateCouponError,
    InvalidCouponError,
    InvalidMedicationPolicyError,
    InvalidProductPriceError,
    InvalidPromotionError,
    InvalidQuoteRequestError,
    OverlappingPricePeriodError,
    PmcRequiredError,
    PriceNotFoundError,
)
from bemfarma.modules.pricing.interfaces import PricingQueryService, PricingStaffService
from bemfarma.platform.auth.dependencies import AccessClaims, rejected_token
from bemfarma.platform.http import codes as http_codes
from bemfarma.platform.http.dependencies import get_session
from bemfarma.platform.http.exceptions import HttpError
from bemfarma.platform.http.responses import success_response
from bemfarma.shared.money import Money

logger = logging.getLogger(__name__)


def get_pharmacy_state(request: Request) -> str:
    """The pharmacy's registered state (UF), set from `PHARMACY_STATE` at startup (ADR 0008)."""
    pharmacy_state = request.app.state.pharmacy_state
    if not isinstance(pharmacy_state, str):
        raise RuntimeError('The application has no pharmacy state; build it with config.app.create_app().')
    return pharmacy_state


def pricing_query_service(
    session: Annotated[Session, Depends(get_session)],
    pharmacy_state: Annotated[str, Depends(get_pharmacy_state)],
) -> PricingQueryService:
    return get_pricing_query_service(session, pharmacy_state=pharmacy_state)


def pricing_staff_service(session: Annotated[Session, Depends(get_session)]) -> PricingStaffService:
    return get_pricing_staff_service(session)


Pricing = Annotated[PricingQueryService, Depends(pricing_query_service)]
PricingStaff = Annotated[PricingStaffService, Depends(pricing_staff_service)]


def current_customer_id(claims: AccessClaims, service: Pricing) -> uuid.UUID:
    """Subject of a valid access token whose account is still active."""
    if not service.is_active_user(user_id=claims.subject):
        logger.info('pricing.access_token_subject_inactive', extra={'user_id': str(claims.subject)})
        raise rejected_token()
    return claims.subject


def current_staff_id(claims: AccessClaims, service: PricingStaff) -> uuid.UUID:
    """Subject of a valid access token that belongs to an active staff member, else 403."""
    if not service.is_active_staff(user_id=claims.subject):
        logger.info('pricing.staff_access_denied', extra={'user_id': str(claims.subject)})
        raise HttpError(status.HTTP_403_FORBIDDEN, http_codes.FORBIDDEN)
    return claims.subject


CustomerId = Annotated[uuid.UUID, Depends(current_customer_id)]
StaffId = Annotated[uuid.UUID, Depends(current_staff_id)]

router = APIRouter(prefix='/pricing', tags=['pricing'])


@router.get('/products/{product_id:uuid}/', name='pricing:public-price')
def get_public_price(product_id: uuid.UUID, service: Pricing) -> JSONResponse:
    """Public storefront price in the pharmacy's state. Checkout re-prices through a quote."""
    try:
        price = service.get_public_price(product_id=product_id)
    except (ProductNotFoundError, PriceNotFoundError) as error:
        logger.warning('pricing.public_price_not_found', extra={'product_id': str(product_id)})
        raise HttpError(status.HTTP_404_NOT_FOUND, error.code) from error
    except PmcRequiredError as error:
        logger.warning('pricing.public_price_blocked', extra={'product_id': str(product_id)})
        raise HttpError(status.HTTP_409_CONFLICT, error.code) from error
    logger.info('pricing.public_price_retrieved', extra={'product_id': str(product_id)})
    return success_response(
        codes.PUBLIC_PRICE_RETRIEVED, PublicPriceSchema.model_validate(price), http_status=status.HTTP_200_OK
    )


@router.post('/quotes/', name='pricing:quote')
def create_quote(body: QuoteRequestSchema, customer_id: CustomerId, service: Pricing) -> JSONResponse:
    """Price items for one of the customer's stored addresses; re-quote whenever the address changes."""
    lines = [QuoteLineInput(product_id=line.product_id, quantity=line.quantity) for line in body.lines]
    try:
        quote = service.quote_for_address(
            customer_id=customer_id, address_id=body.address_id, lines=lines, coupon_code=body.coupon_code
        )
    except (AddressNotFoundError, ProductNotFoundError, PriceNotFoundError) as error:
        logger.warning('pricing.quote_not_found', extra={'reason': error.code})
        raise HttpError(status.HTTP_404_NOT_FOUND, error.code) from error
    except InvalidQuoteRequestError as error:
        logger.warning('pricing.quote_rejected', extra={'reason': error.code})
        raise HttpError(status.HTTP_400_BAD_REQUEST, error.code) from error
    except (DeliveryStateNotEligibleError, PmcRequiredError, CouponNotApplicableError) as error:
        logger.warning('pricing.quote_not_eligible', extra={'reason': error.code})
        raise HttpError(status.HTTP_422_UNPROCESSABLE_CONTENT, error.code) from error
    logger.info('pricing.quote_created', extra={'customer_id': str(customer_id), 'lines': len(lines)})
    return success_response(
        codes.QUOTE_CREATED, PriceQuoteSchema.model_validate(quote), http_status=status.HTTP_200_OK
    )


@router.post('/prices/', name='pricing:product-price')
def set_product_price(
    body: ProductPriceInputSchema, staff_id: StaffId, service: PricingStaff
) -> JSONResponse:
    price_input = ProductPriceInput(
        product_id=body.product_id,
        tier=body.tier.value,
        price=Money(body.price_cents),
        effective_from=body.effective_from,
        effective_to=body.effective_to,
    )
    try:
        price = service.set_product_price(price=price_input)
    except ProductNotFoundError as error:
        logger.warning('pricing.product_price_not_found', extra={'product_id': str(body.product_id)})
        raise HttpError(status.HTTP_404_NOT_FOUND, error.code) from error
    except InvalidProductPriceError as error:
        logger.warning('pricing.product_price_rejected', extra={'reason': error.code})
        raise HttpError(status.HTTP_400_BAD_REQUEST, error.code) from error
    except OverlappingPricePeriodError as error:
        logger.warning('pricing.product_price_conflict', extra={'reason': error.code})
        raise HttpError(status.HTTP_409_CONFLICT, error.code) from error
    logger.info('pricing.product_price_set', extra={'price_id': str(price.id), 'staff_id': str(staff_id)})
    return success_response(
        codes.PRODUCT_PRICE_SET, ProductPriceSchema.model_validate(price), http_status=status.HTTP_201_CREATED
    )


@router.post('/promotions/', name='pricing:promotion-create')
def create_promotion(body: PromotionInputSchema, staff_id: StaffId, service: PricingStaff) -> JSONResponse:
    promotion_input = PromotionInput(
        name=body.name,
        product_id=body.product_id,
        discount_kind=body.discount_kind.value,
        discount_value=body.discount_value,
        stackable=body.stackable,
        effective_from=body.effective_from,
        effective_to=body.effective_to,
    )
    try:
        promotion = service.create_promotion(promotion=promotion_input)
    except ProductNotFoundError as error:
        logger.warning('pricing.promotion_product_not_found', extra={'product_id': str(body.product_id)})
        raise HttpError(status.HTTP_404_NOT_FOUND, error.code) from error
    except InvalidPromotionError as error:
        logger.warning('pricing.promotion_rejected', extra={'reason': error.code})
        raise HttpError(status.HTTP_400_BAD_REQUEST, error.code) from error
    logger.info(
        'pricing.promotion_created', extra={'promotion_id': str(promotion.id), 'staff_id': str(staff_id)}
    )
    return success_response(
        codes.PROMOTION_CREATED,
        PromotionSchema.model_validate(promotion),
        http_status=status.HTTP_201_CREATED,
    )


@router.post('/coupons/', name='pricing:coupon-create')
def create_coupon(body: CouponInputSchema, staff_id: StaffId, service: PricingStaff) -> JSONResponse:
    coupon_input = CouponInput(
        code=body.code,
        discount_kind=body.discount_kind.value,
        discount_value=body.discount_value,
        stackable=body.stackable,
        max_redemptions=body.max_redemptions,
        effective_from=body.effective_from,
        effective_to=body.effective_to,
    )
    try:
        coupon = service.create_coupon(coupon=coupon_input)
    except InvalidCouponError as error:
        logger.warning('pricing.coupon_rejected', extra={'reason': error.code})
        raise HttpError(status.HTTP_400_BAD_REQUEST, error.code) from error
    except DuplicateCouponError as error:
        logger.warning('pricing.coupon_conflict', extra={'reason': error.code})
        raise HttpError(status.HTTP_409_CONFLICT, error.code) from error
    logger.info('pricing.coupon_created', extra={'coupon_id': str(coupon.id), 'staff_id': str(staff_id)})
    return success_response(
        codes.COUPON_CREATED, CouponSchema.model_validate(coupon), http_status=status.HTTP_201_CREATED
    )


@router.post('/medication-policies/', name='pricing:medication-policy-create')
def record_medication_policy(
    body: MedicationPolicyInputSchema, staff_id: StaffId, service: PricingStaff
) -> JSONResponse:
    policy_input = MedicationPolicyInput(
        product_id=body.product_id,
        requires_pmc=body.requires_pmc,
        max_units_per_cpf=body.max_units_per_cpf,
        window_days=body.window_days,
        source=body.source,
        effective_from=body.effective_from,
    )
    try:
        policy = service.record_medication_policy(policy=policy_input)
    except ProductNotFoundError as error:
        logger.warning('pricing.policy_product_not_found', extra={'product_id': str(body.product_id)})
        raise HttpError(status.HTTP_404_NOT_FOUND, error.code) from error
    except InvalidMedicationPolicyError as error:
        logger.warning('pricing.policy_rejected', extra={'reason': error.code})
        raise HttpError(status.HTTP_400_BAD_REQUEST, error.code) from error
    logger.info(
        'pricing.medication_policy_recorded', extra={'policy_id': str(policy.id), 'staff_id': str(staff_id)}
    )
    return success_response(
        codes.MEDICATION_POLICY_RECORDED,
        MedicationPolicySchema.model_validate(policy),
        http_status=status.HTTP_201_CREATED,
    )
