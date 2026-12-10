"""Brazilian identifiers and states shared by several contexts."""

from django.db import models


class BrazilianState(models.TextChoices):
    """Federative units (UF) by their official two-letter acronyms."""

    AC = 'AC'
    AL = 'AL'
    AP = 'AP'
    AM = 'AM'
    BA = 'BA'
    CE = 'CE'
    DF = 'DF'
    ES = 'ES'
    GO = 'GO'
    MA = 'MA'
    MT = 'MT'
    MS = 'MS'
    MG = 'MG'
    PA = 'PA'
    PB = 'PB'
    PR = 'PR'
    PE = 'PE'
    PI = 'PI'
    RJ = 'RJ'
    RN = 'RN'
    RS = 'RS'
    RO = 'RO'
    RR = 'RR'
    SC = 'SC'
    SP = 'SP'
    SE = 'SE'
    TO = 'TO'


def only_digits(value: str) -> str:
    return ''.join(character for character in value if character.isdigit())


def is_valid_cpf(value: str) -> bool:
    """Validate a CPF by its two check digits; punctuation is ignored."""
    digits = only_digits(value)
    if len(digits) != 11 or len(set(digits)) == 1:
        return False
    numbers = [int(digit) for digit in digits]
    for position in (9, 10):
        total = sum(
            number * weight
            for number, weight in zip(numbers[:position], range(position + 1, 1, -1), strict=True)
        )
        check_digit = (total * 10) % 11 % 10
        if numbers[position] != check_digit:
            return False
    return True


def mask_cpf(digits: str) -> str:
    """Show only the middle six digits, as in `***.456.789-**`."""
    return f'***.{digits[3:6]}.{digits[6:9]}-**'


def is_valid_cep(value: str) -> bool:
    return len(only_digits(value)) == 8


def is_valid_ean13(value: str) -> bool:
    """Validate a GTIN-13/EAN-13 code by its GS1 check digit."""
    if len(value) != 13 or not value.isdigit():
        return False
    numbers = [int(digit) for digit in value]
    total = sum(number * (3 if index % 2 else 1) for index, number in enumerate(numbers[:12]))
    return (10 - total % 10) % 10 == numbers[12]
