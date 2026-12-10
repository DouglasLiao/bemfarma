"""Password hashing: Argon2 (pwdlib) for new hashes, Django's PBKDF2 format verified for old ones."""

import base64
import hashlib
import hmac

from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from pwdlib.hashers.argon2 import Argon2Hasher

from bemfarma.modules.accounts.constants import (
    DJANGO_HASH_PARTS,
    DJANGO_HASH_SEPARATOR,
    DJANGO_PBKDF2_ALGORITHM,
    DJANGO_PBKDF2_DIGEST,
    TIMING_EQUALIZER_PASSWORD,
    UNUSABLE_PASSWORD_PREFIX,
)


def _text(value: str | bytes) -> str:
    return value.decode() if isinstance(value, bytes) else value


class DjangoPbkdf2Hasher:
    """Verifies `pbkdf2_sha256$<iterations>$<salt>$<base64 hash>`; never produces new hashes."""

    @classmethod
    def identify(cls, hash: str | bytes) -> bool:  # noqa: A002 - pwdlib's protocol name
        return _text(hash).startswith(f'{DJANGO_PBKDF2_ALGORITHM}{DJANGO_HASH_SEPARATOR}')

    def hash(self, password: str | bytes, *, salt: bytes | None = None) -> str:
        raise NotImplementedError('Django PBKDF2 hashes are only verified; new hashes use Argon2.')

    def verify(self, password: str | bytes, hash: str | bytes) -> bool:  # noqa: A002
        parts = _text(hash).split(DJANGO_HASH_SEPARATOR, DJANGO_HASH_PARTS - 1)
        if len(parts) != DJANGO_HASH_PARTS or not parts[1].isdigit():
            return False
        _, iterations, salt, expected = parts
        derived = hashlib.pbkdf2_hmac(
            DJANGO_PBKDF2_DIGEST, _text(password).encode(), salt.encode(), int(iterations)
        )
        return hmac.compare_digest(base64.b64encode(derived).decode('ascii').strip(), expected)

    def check_needs_rehash(self, hash: str | bytes) -> bool:  # noqa: A002
        return True


password_hash = PasswordHash((Argon2Hasher(), DjangoPbkdf2Hasher()))


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, stored_hash: str) -> tuple[bool, str | None]:
    """Whether the password matches, and a new Argon2 hash when the stored one must be upgraded."""
    if not stored_hash or stored_hash.startswith(UNUSABLE_PASSWORD_PREFIX):
        return False, None
    try:
        return password_hash.verify_and_update(password, stored_hash)
    except UnknownHashError:
        return False, None


def spend_verification_time(password: str) -> None:
    """Hash once when there is no account, so unknown emails are not faster than wrong passwords."""
    password_hash.hash(password or TIMING_EQUALIZER_PASSWORD)
