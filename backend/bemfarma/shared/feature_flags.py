"""Deployment-level feature flags validated at startup (ADR 0009)."""

from enum import StrEnum


class TransitionsBackend(StrEnum):
    PYTHON = 'python'


IMPLEMENTED_TRANSITIONS_BACKENDS: frozenset[TransitionsBackend] = frozenset({TransitionsBackend.PYTHON})


class UnsupportedTransitionsBackendError(ValueError):
    def __init__(self, raw_value: str) -> None:
        supported = ', '.join(sorted(backend.value for backend in IMPLEMENTED_TRANSITIONS_BACKENDS))
        super().__init__(
            f'TRANSITIONS_BACKEND={raw_value!r} is not implemented. Supported values: {supported}.'
        )


def parse_transitions_backend(raw_value: str) -> TransitionsBackend:
    """Return the configured backend or fail when it has no validated implementation."""
    normalized = raw_value.strip().lower()
    for backend in IMPLEMENTED_TRANSITIONS_BACKENDS:
        if backend.value == normalized:
            return backend
    raise UnsupportedTransitionsBackendError(raw_value)
