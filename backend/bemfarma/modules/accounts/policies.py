"""Pure validation rules of the accounts context."""

import gzip
import re
from difflib import SequenceMatcher
from functools import cache

from bemfarma.modules.accounts.constants import (
    ATTRIBUTE_SEPARATOR_PATTERN,
    COMMON_PASSWORDS_FILE,
    MAX_ATTRIBUTE_SIMILARITY,
    MIN_PASSWORD_LENGTH,
    REQUIRED_ADDRESS_FIELDS,
    SIMILARITY_LENGTH_RATIO,
)
from bemfarma.modules.accounts.dtos import AddressInput
from bemfarma.modules.accounts.exceptions import InvalidAddressError
from bemfarma.shared.brazil import BrazilianState, is_valid_cep, only_digits


def normalize_address(address: AddressInput) -> dict[str, str]:
    """Return trimmed address fields ready to persist, or raise InvalidAddressError."""
    fields = {
        'recipient_name': address.recipient_name.strip(),
        'postal_code': only_digits(address.postal_code),
        'street': address.street.strip(),
        'number': address.number.strip(),
        'complement': address.complement.strip(),
        'district': address.district.strip(),
        'city': address.city.strip(),
        'state': address.state.strip().upper(),
    }
    missing = [name for name in REQUIRED_ADDRESS_FIELDS if not fields[name]]
    if missing:
        raise InvalidAddressError(f'Missing address fields: {", ".join(missing)}.')
    if not is_valid_cep(fields['postal_code']):
        raise InvalidAddressError('CEP must have eight digits.')
    if fields['state'] not in BrazilianState:
        raise InvalidAddressError(f'Unknown state (UF): {fields["state"]!r}.')
    return fields


@cache
def common_passwords() -> frozenset[str]:
    with gzip.open(COMMON_PASSWORDS_FILE, 'rt', encoding='utf-8') as lines:
        return frozenset(line.strip() for line in lines)


def _too_similar(password: str, attribute: str) -> bool:
    """Compare with the whole attribute and its parts (for example, both halves of an email)."""
    value = attribute.lower()
    for part in [*re.split(ATTRIBUTE_SEPARATOR_PATTERN, value), value]:
        if not part:
            continue
        # A value far shorter than the password cannot reach the threshold; skip the matcher.
        if len(password) >= SIMILARITY_LENGTH_RATIO * len(part) and len(part) < (
            MAX_ATTRIBUTE_SIMILARITY / 2 * len(password)
        ):
            continue
        if SequenceMatcher(a=password, b=part).quick_ratio() >= MAX_ATTRIBUTE_SIMILARITY:
            return True
    return False


def password_problems(password: str, *, email: str, full_name: str) -> list[str]:
    """Reasons a password is too weak; empty when it is acceptable."""
    problems: list[str] = []
    lowered = password.lower()
    for attribute in (email, full_name):
        if attribute and _too_similar(lowered, attribute):
            problems.append('The password is too similar to your personal information.')
            break
    if len(password) < MIN_PASSWORD_LENGTH:
        problems.append(f'The password must contain at least {MIN_PASSWORD_LENGTH} characters.')
    if lowered.strip() in common_passwords():
        problems.append('The password is too common.')
    if password.isdigit():
        problems.append('The password is entirely numeric.')
    return problems
