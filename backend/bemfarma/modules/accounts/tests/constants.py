"""Shared constants for accounts tests. All values are synthetic."""

VALID_CPF = '529.982.247-25'
OTHER_VALID_CPF = '111.444.777-35'
INVALID_CPF = '529.982.247-24'
STRONG_PASSWORD = 'synthetic-Passw0rd-2027'
WEAK_PASSWORD = '12345678'

CUSTOMER_EMAIL = 'customer@example.test'
CUSTOMER_NAME = 'Synthetic Customer'
WRONG_PASSWORD = 'synthetic-Wr0ng-password'
REGISTER_URL = '/api/v1/accounts/register/'
LOGIN_URL = '/api/v1/accounts/auth/login/'
REFRESH_URL = '/api/v1/accounts/auth/refresh/'
LOGOUT_URL = '/api/v1/accounts/auth/logout/'
PROFILE_URL = '/api/v1/accounts/me/'
ADDRESSES_URL = '/api/v1/accounts/me/addresses/'
