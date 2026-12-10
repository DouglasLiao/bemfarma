import pytest

from bemfarma.shared.feature_flags import (
    TransitionsBackend,
    UnsupportedTransitionsBackendError,
    parse_transitions_backend,
)


@pytest.mark.parametrize('raw_value', ['python', ' Python '])
def test_python_backend_is_accepted(raw_value: str) -> None:
    assert parse_transitions_backend(raw_value) is TransitionsBackend.PYTHON


@pytest.mark.parametrize('raw_value', ['go', '', 'rust'])
def test_unimplemented_backend_prevents_startup(raw_value: str) -> None:
    with pytest.raises(UnsupportedTransitionsBackendError):
        parse_transitions_backend(raw_value)
