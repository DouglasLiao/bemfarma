"""HTTP exception raised by views and routes to answer with a coded error envelope."""

from collections.abc import Mapping

from bemfarma.platform.http.constants import ERROR_PREFIX


class HttpError(Exception):
    """Raise from a route, as `raise HttpError(status.HTTP_404_NOT_FOUND, 'error.<context>_<detail>')`.

    The registered exception handlers render it as `{"detail": "<code>"}` with the given status.
    """

    def __init__(self, status_code: int, detail_code: str, headers: Mapping[str, str] | None = None) -> None:
        if not detail_code.startswith(ERROR_PREFIX):
            raise ValueError(f'Error codes must start with "{ERROR_PREFIX}", got {detail_code!r}.')
        super().__init__(detail_code)
        self.status_code = status_code
        self.detail_code = detail_code
        self.headers = dict(headers) if headers else None
