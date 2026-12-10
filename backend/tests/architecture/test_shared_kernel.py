import pytest

from bemfarma.shared.brazil import is_valid_cep, is_valid_cpf, is_valid_ean13, mask_cpf
from bemfarma.shared.money import Money


@pytest.mark.parametrize('cpf', ['529.982.247-25', '52998224725', '111.444.777-35'])
def test_valid_cpfs_are_accepted(cpf: str) -> None:
    assert is_valid_cpf(cpf)


@pytest.mark.parametrize('cpf', ['529.982.247-24', '111.111.111-11', '1234567890', ''])
def test_invalid_cpfs_are_rejected(cpf: str) -> None:
    assert not is_valid_cpf(cpf)


def test_cpf_mask_hides_first_and_check_digits() -> None:
    assert mask_cpf('52998224725') == '***.982.247-**'


@pytest.mark.parametrize(('cep', 'expected'), [('01310-100', True), ('0131010', False)])
def test_cep_has_eight_digits(cep: str, expected: bool) -> None:
    assert is_valid_cep(cep) is expected


@pytest.mark.parametrize(
    ('ean', 'expected'), [('0000000000017', True), ('0000000000024', True), ('0000000000018', False)]
)
def test_ean13_check_digit(ean: str, expected: bool) -> None:
    assert is_valid_ean13(ean) is expected


def test_money_adds_cents_in_the_same_currency() -> None:
    assert Money(1890) + Money(110) == Money(2000)
    with pytest.raises(ValueError):
        Money(100) + Money(100, 'USD')


def test_money_rejects_non_integer_amounts() -> None:
    with pytest.raises(TypeError):
        Money(True)
