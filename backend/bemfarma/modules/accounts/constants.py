"""Constants of the accounts context."""

from pathlib import Path

SCHEMA = 'accounts'

REQUIRED_ADDRESS_FIELDS = ('recipient_name', 'street', 'number', 'district', 'city')

# Password policy (the rules the Django validators applied before ADR 0015).
MIN_PASSWORD_LENGTH = 10
MAX_ATTRIBUTE_SIMILARITY = 0.7
SIMILARITY_LENGTH_RATIO = 10
COMMON_PASSWORDS_FILE = Path(__file__).resolve().parent / 'data' / 'common-passwords.txt.gz'
ATTRIBUTE_SEPARATOR_PATTERN = r'\W+'

# Password hashes: Argon2 for new hashes; Django's PBKDF2 format is still verified so accounts
# created before ADR 0015 can log in, and is rewritten to Argon2 on that login.
DJANGO_PBKDF2_ALGORITHM = 'pbkdf2_sha256'
DJANGO_HASH_SEPARATOR = '$'
DJANGO_HASH_PARTS = 4
DJANGO_PBKDF2_DIGEST = 'sha256'
# Prefix of Django's unusable passwords (`set_unusable_password`); such accounts cannot log in.
UNUSABLE_PASSWORD_PREFIX = '!'  # noqa: S105 - a hash marker, not a credential
# Hashed when the email is unknown, so failed logins take as long as wrong passwords.
TIMING_EQUALIZER_PASSWORD = 'timing-equalizer-password'  # noqa: S105 - not a credential
