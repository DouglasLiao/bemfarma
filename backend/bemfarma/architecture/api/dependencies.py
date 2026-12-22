"""Access control of /docs-diagram, driven by `Settings.docs_diagram_access` (ADR 0014, ADR 0015).

Disabled: answer 404 as if the route did not exist. Staff: a valid access token whose subject is an
active staff member (`StaffSubject`); anonymous requests get 401 and other users 403.
"""

from typing import Annotated

from fastapi import Depends, Request, status

from bemfarma.architecture.access_modes import DocsDiagramAccess
from bemfarma.platform.auth.dependencies import StaffSubject
from bemfarma.platform.http import codes
from bemfarma.platform.http.exceptions import HttpError
from config.environment import Settings


def get_app_settings(request: Request) -> Settings:
    settings = request.app.state.settings
    if not isinstance(settings, Settings):
        raise RuntimeError('The application has no settings; build it with config.app.create_app().')
    return settings


AppSettings = Annotated[Settings, Depends(get_app_settings)]


def require_enabled(settings: AppSettings) -> None:
    if settings.docs_diagram_access == DocsDiagramAccess.DISABLED:
        raise HttpError(status.HTTP_404_NOT_FOUND, codes.NOT_FOUND)


StaffId = StaffSubject
