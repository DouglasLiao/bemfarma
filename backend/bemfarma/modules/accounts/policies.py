"""Pure validation rules of the accounts context."""

from bemfarma.modules.accounts.constants import REQUIRED_ADDRESS_FIELDS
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
    if fields['state'] not in BrazilianState.values:
        raise InvalidAddressError(f'Unknown state (UF): {fields["state"]!r}.')
    return fields
