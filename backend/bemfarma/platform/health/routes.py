"""Health route: answers only when the process can reach PostgreSQL."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from bemfarma.platform.database import atomic
from bemfarma.platform.http import codes
from bemfarma.platform.http.dependencies import get_session
from bemfarma.platform.http.exceptions import HttpError
from bemfarma.platform.http.responses import success_response

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get('/health/')
def health(session: Annotated[Session, Depends(get_session)]) -> JSONResponse:
    try:
        with atomic(session):
            session.execute(text('SELECT 1'))
    except SQLAlchemyError as error:
        logger.warning('platform.health_database_unavailable', extra={'error_type': type(error).__name__})
        raise HttpError(status.HTTP_503_SERVICE_UNAVAILABLE, codes.SERVICE_UNAVAILABLE) from error
    return success_response(codes.PLATFORM_HEALTHY, {}, http_status=status.HTTP_200_OK)
