"""Serve the committed architecture graph; nothing is analyzed at request time."""

import json
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse

from bemfarma.architecture.api import codes
from bemfarma.architecture.api.dependencies import AppSettings, StaffId, require_enabled
from bemfarma.architecture.constants import METADATA_KEYS
from bemfarma.platform.http.exceptions import HttpError
from bemfarma.platform.http.responses import success_response

logger = logging.getLogger(__name__)

router = APIRouter(tags=['docs-diagram'], dependencies=[Depends(require_enabled)])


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


@router.get('/data.json', name='docs_diagram:data')
def architecture_graph(staff_id: StaffId, settings: AppSettings) -> JSONResponse:
    """Normalized architecture graph rendered by the /docs-diagram page (staff only)."""
    graph = load_graph(settings.docs_diagram_data_path)
    logger.info('architecture.graph_served', extra={'user_id': str(staff_id)})
    return success_response(codes.GRAPH_RETRIEVED, graph, http_status=status.HTTP_200_OK)


@router.get('/metadata', name='docs_diagram:metadata')
def architecture_metadata(staff_id: StaffId, settings: AppSettings) -> JSONResponse:
    """Schema version, stack, groups, statistics, and known limitations, without nodes and edges."""
    graph = load_graph(settings.docs_diagram_data_path)
    metadata = {key: graph[key] for key in METADATA_KEYS if key in graph}
    return success_response(codes.METADATA_RETRIEVED, metadata, http_status=status.HTTP_200_OK)
