"""Serve the committed architecture graph; nothing is analyzed at request time."""

import json
import logging
from pathlib import Path

from django.conf import settings
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from bemfarma.architecture.api import codes
from bemfarma.architecture.api.permissions import DocsDiagramAccessPermission
from bemfarma.platform.auth.authentication import JwtAuthentication
from bemfarma.platform.http.drf.responses import success_response
from bemfarma.platform.http.exceptions import HttpError

logger = logging.getLogger(__name__)

# Staff sign in through the Django admin, whose session cookie the Next.js rewrite forwards; the
# project default is JWT only, so the session is accepted here explicitly (GET only, no CSRF risk).
DOCS_DIAGRAM_AUTHENTICATION = (SessionAuthentication, JwtAuthentication)

METADATA_KEYS = (
    'schemaVersion',
    'project',
    'layers',
    'nodeTypes',
    'edgeTypes',
    'groups',
    'stats',
    'limitations',
)


def load_graph(path: Path) -> dict[str, object]:
    """Read the generated graph, or raise HttpError 503 when it is missing or unreadable."""
    try:
        loaded: object = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError as error:
        logger.error('architecture.graph_missing', extra={'file': path.name})
        raise HttpError(status.HTTP_503_SERVICE_UNAVAILABLE, codes.GRAPH_UNAVAILABLE) from error
    except (OSError, ValueError) as error:
        logger.error(
            'architecture.graph_unreadable', extra={'file': path.name, 'error': type(error).__name__}
        )
        raise HttpError(status.HTTP_503_SERVICE_UNAVAILABLE, codes.GRAPH_UNAVAILABLE) from error
    if not isinstance(loaded, dict):
        logger.error('architecture.graph_unreadable', extra={'file': path.name, 'error': 'not_an_object'})
        raise HttpError(status.HTTP_503_SERVICE_UNAVAILABLE, codes.GRAPH_UNAVAILABLE)
    return {str(key): value for key, value in loaded.items()}


class ArchitectureGraphView(APIView):
    """Normalized architecture graph rendered by the /docs-diagram page (staff only)."""

    authentication_classes = DOCS_DIAGRAM_AUTHENTICATION
    permission_classes = [DocsDiagramAccessPermission]

    def get(self, request: Request) -> Response:
        graph = load_graph(Path(settings.DOCS_DIAGRAM_DATA_PATH))
        logger.info('architecture.graph_served', extra={'user_id': str(request.user.pk)})
        return success_response(codes.GRAPH_RETRIEVED, graph, http_status=status.HTTP_200_OK)


class ArchitectureMetadataView(APIView):
    """Schema version, stack, groups, statistics, and known limitations, without nodes and edges."""

    authentication_classes = DOCS_DIAGRAM_AUTHENTICATION
    permission_classes = [DocsDiagramAccessPermission]

    def get(self, request: Request) -> Response:
        graph = load_graph(Path(settings.DOCS_DIAGRAM_DATA_PATH))
        metadata = {key: graph[key] for key in METADATA_KEYS if key in graph}
        return success_response(codes.METADATA_RETRIEVED, metadata, http_status=status.HTTP_200_OK)
