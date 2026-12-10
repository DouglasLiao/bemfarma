"""Constants of JWT authentication."""

ALGORITHM = 'HS256'
ISSUER = 'bemfarma'
AUTH_SCHEME = 'Bearer'
ACCESS_KIND = 'access'
REFRESH_KIND = 'refresh'
LEEWAY_SECONDS = 10
MIN_SIGNING_KEY_LENGTH = 32

CLAIM_SUBJECT = 'sub'
CLAIM_JTI = 'jti'
CLAIM_KIND = 'typ'
CLAIM_FAMILY_ID = 'fam'
CLAIM_ISSUED_AT = 'iat'
CLAIM_EXPIRES_AT = 'exp'
CLAIM_ISSUER = 'iss'
REQUIRED_CLAIMS = [
    CLAIM_SUBJECT,
    CLAIM_JTI,
    CLAIM_KIND,
    CLAIM_ISSUED_AT,
    CLAIM_EXPIRES_AT,
    CLAIM_ISSUER,
]

AUTH_INVALID_CODE = 'error.auth_token_invalid'
AUTH_EXPIRED_CODE = 'error.auth_token_expired'

AUTHORIZATION_HEADER = 'Authorization'
AUTHORIZATION_PARTS = 2  # scheme and token
