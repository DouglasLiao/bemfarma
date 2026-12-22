"""Shared constants for accounts tests. All values are synthetic."""

VALID_CPF = '529.982.247-25'
OTHER_VALID_CPF = '111.444.777-35'
INVALID_CPF = '529.982.247-24'
STRONG_PASSWORD = 'synthetic-Passw0rd-2027'
WEAK_PASSWORD = '12345678'

CUSTOMER_EMAIL = 'customer@example.com'
OTHER_EMAIL = 'other-customer@example.com'
CUSTOMER_NAME = 'Synthetic Customer'
WRONG_PASSWORD = 'synthetic-Wr0ng-password'
REGISTER_URL = '/api/v1/accounts/register/'
LOGIN_URL = '/api/v1/accounts/auth/login/'
REFRESH_URL = '/api/v1/accounts/auth/refresh/'
LOGOUT_URL = '/api/v1/accounts/auth/logout/'
PROFILE_URL = '/api/v1/accounts/me/'
ADDRESSES_URL = '/api/v1/accounts/me/addresses/'

# Django's PBKDF2 format (`pbkdf2_sha256$<iterations>$<salt>$<hash>`) of STRONG_PASSWORD, with a
# synthetic salt and few iterations, as accounts created before ADR 0015 store it.
LEGACY_SALT = 'syntheticsalt'
LEGACY_ITERATIONS = 1000
STAFF_EMAIL = 'staff@example.com'
STAFF_NAME = 'Synthetic Staff'

# Documentation addresses (RFC 5737) for clients behind different IPs.
CLIENT_ADDRESSES = ('203.0.113.10', '203.0.113.11', '203.0.113.12')
SHA256_HEX_LENGTH = 64
