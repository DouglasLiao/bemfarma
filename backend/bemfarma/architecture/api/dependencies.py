"""Access control of /docs-diagram, driven by `Settings.docs_diagram_access` (ADR 0014, ADR 0015).

Disabled: answer 404 as if the route did not exist. Staff: a valid access token whose subject is an
active staff member; anonymous requests get 401 and other users 403.
"""

import logging
import uuid
from typing import Annotated

from fastapi import Depends, Request, status
from sqlalchemy.orm import Session

from bemfarma.architecture.access_modes import DocsDiagramAccess
from bemfarma.modules.accounts.services import is_active_staff
from bemfarma.platform.auth.dependencies import AccessClaims
from bemfarma.platform.http import codes
from bemfarma.platform.http.dependencies import get_session
from bemfarma.platform.http.exceptions import HttpError
from config.environment import Settings

logger = logging.getLogger(__name__)


def get_app_settings(request: Request) -> Settings:
    settings = request.app.state.settings
    if not isinstance(settings, Settings):
        raise RuntimeError('The application has no settings; build it with config.app.create_app().')
    return settings


AppSettings = Annotated[Settings, Depends(get_app_settings)]


def require_enabled(settings: AppSettings) -> None:
    if settings.docs_diagram_access == DocsDiagramAccess.DISABLED:
        raise HttpError(status.HTTP_404_NOT_FOUND, codes.NOT_FOUND)


def require_staff(claims: AccessClaims, session: Annotated[Session, Depends(get_session)]) -> uuid.UUID:
    if not is_active_staff(session, user_id=claims.subject):
        logger.info('architecture.access_denied', extra={'user_id': str(claims.subject)})
        raise HttpError(status.HTTP_403_FORBIDDEN, codes.FORBIDDEN)
    return claims.subject


StaffId = Annotated[uuid.UUID, Depends(require_staff)]
