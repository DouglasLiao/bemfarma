"""Access control of /docs-diagram, driven by settings.DOCS_DIAGRAM_ACCESS."""

from django.conf import settings
from rest_framework.exceptions import NotFound
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from bemfarma.architecture.access_modes import DocsDiagramAccess


class DocsDiagramAccessPermission(BasePermission):
    """Disabled: answer 404 as if the route did not exist. Staff: active staff users only."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        if settings.DOCS_DIAGRAM_ACCESS == DocsDiagramAccess.DISABLED:
            raise NotFound
        user = request.user
        return bool(user.is_authenticated and user.is_active and getattr(user, 'is_staff', False))
