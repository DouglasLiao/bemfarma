"""DRF-only exceptions of the HTTP conventions."""

from rest_framework.exceptions import AuthenticationFailed

from bemfarma.platform.http.constants import ERROR_PREFIX


class CodedAuthenticationFailed(AuthenticationFailed):
    """401 with a specific `error.*` code; DRF still adds the `WWW-Authenticate` header."""

    def __init__(self, detail_code: str) -> None:
        if not detail_code.startswith(ERROR_PREFIX):
            raise ValueError(f'Error codes must start with "{ERROR_PREFIX}", got {detail_code!r}.')
        super().__init__(detail=detail_code, code=detail_code)
        self.detail_code = detail_code
