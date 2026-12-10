"""DRF response envelopes. Django views build every body through these helpers."""

from collections.abc import Mapping, Sequence

from rest_framework import status
from rest_framework.response import Response

from bemfarma.platform.http.constants import ERROR_PREFIX, SUCCESS_PREFIX

ResponseData = Mapping[str, object] | Sequence[object]


def success_response(code: str, data: ResponseData, http_status: int = status.HTTP_200_OK) -> Response:
    """`{"detail": "success.<context>_<detail>", "data": ...}`."""
    if not code.startswith(SUCCESS_PREFIX):
        raise ValueError(f'Success codes must start with "{SUCCESS_PREFIX}", got {code!r}.')
    return Response({'detail': code, 'data': data}, status=http_status)


def error_response(
    code: str, http_status: int, fields: Mapping[str, Sequence[str]] | None = None
) -> Response:
    """`{"detail": "error.<context>_<detail>"}`, plus per-field codes for validation errors."""
    if not code.startswith(ERROR_PREFIX):
        raise ValueError(f'Error codes must start with "{ERROR_PREFIX}", got {code!r}.')
    body: dict[str, object] = {'detail': code}
    if fields:
        body['fields'] = {name: list(codes) for name, codes in fields.items()}
    return Response(body, status=http_status)
