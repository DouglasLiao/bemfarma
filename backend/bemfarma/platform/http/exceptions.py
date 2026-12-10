"""HTTP exception raised by views to answer with a coded error envelope."""

from rest_framework.exceptions import APIException, AuthenticationFailed


class HttpError(APIException):
    """Raise from a view, as `raise HttpError(status.HTTP_404_NOT_FOUND, 'error.<context>_<detail>')`.

    The coded exception handler renders it as `{"detail": "<code>"}` with the given status.
    """

    def __init__(self, status_code: int, detail_code: str) -> None:
        if not detail_code.startswith('error.'):
            raise ValueError(f'Error codes must start with "error.", got {detail_code!r}.')
        super().__init__(detail=detail_code, code=detail_code)
        self.status_code = status_code
        self.detail_code = detail_code


class CodedAuthenticationFailed(AuthenticationFailed):
    """401 with a specific `error.*` code; DRF still adds the `WWW-Authenticate` header."""

    def __init__(self, detail_code: str) -> None:
        if not detail_code.startswith('error.'):
            raise ValueError(f'Error codes must start with "error.", got {detail_code!r}.')
        super().__init__(detail=detail_code, code=detail_code)
        self.detail_code = detail_code
