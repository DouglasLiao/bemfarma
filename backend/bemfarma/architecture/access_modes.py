"""Access modes of /docs-diagram, parsed from the environment at startup."""

from enum import StrEnum


class DocsDiagramAccess(StrEnum):
    DISABLED = 'disabled'
    STAFF = 'staff'


class UnsupportedDocsDiagramAccessError(ValueError):
    def __init__(self, raw_value: str) -> None:
        supported = ', '.join(mode.value for mode in DocsDiagramAccess)
        super().__init__(
            f'DOCS_DIAGRAM_ACCESS={raw_value!r} is not supported. Supported values: {supported}.'
        )


def parse_docs_diagram_access(raw_value: str | None, *, debug: bool) -> DocsDiagramAccess:
    """Return the configured mode; without a value, staff-only in DEBUG and disabled otherwise."""
    if raw_value is None or not raw_value.strip():
        return DocsDiagramAccess.STAFF if debug else DocsDiagramAccess.DISABLED
    normalized = raw_value.strip().lower()
    for mode in DocsDiagramAccess:
        if mode.value == normalized:
            return mode
    raise UnsupportedDocsDiagramAccessError(raw_value)
