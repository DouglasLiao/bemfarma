"""Response envelopes. Routes build every body through these helpers."""

from collections.abc import Mapping, Sequence

from fastapi import status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from bemfarma.platform.http.constants import ERROR_PREFIX, SUCCESS_PREFIX

ResponseData = BaseModel | Mapping[str, object] | Sequence[object]


def success_response(code: str, data: ResponseData, http_status: int = status.HTTP_200_OK) -> JSONResponse:
    """`{"detail": "success.<context>_<detail>", "data": ...}`."""
    if not code.startswith(SUCCESS_PREFIX):
        raise ValueError(f'Success codes must start with "{SUCCESS_PREFIX}", got {code!r}.')
    content: object = jsonable_encoder({'detail': code, 'data': data})
    return JSONResponse(content, status_code=http_status)


def error_response(
    code: str,
    http_status: int,
    fields: Mapping[str, Sequence[str]] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    """`{"detail": "error.<context>_<detail>"}`, plus per-field codes for validation errors."""
    if not code.startswith(ERROR_PREFIX):
        raise ValueError(f'Error codes must start with "{ERROR_PREFIX}", got {code!r}.')
    body: dict[str, object] = {'detail': code}
    if fields:
        body['fields'] = {name: list(field_codes) for name, field_codes in fields.items()}
    return JSONResponse(body, status_code=http_status, headers=headers)
