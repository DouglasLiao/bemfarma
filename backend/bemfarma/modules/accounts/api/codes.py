"""Success codes of the accounts HTTP adapter; error codes live on the domain exceptions."""

CUSTOMER_REGISTERED = 'success.accounts_customer_registered'
LOGGED_IN = 'success.accounts_logged_in'
SESSION_REFRESHED = 'success.accounts_session_refreshed'
LOGGED_OUT = 'success.accounts_logged_out'
PROFILE_RETRIEVED = 'success.accounts_profile_retrieved'
ADDRESSES_LISTED = 'success.accounts_addresses_listed'
ADDRESS_ADDED = 'success.accounts_address_added'

AUTH_THROTTLE_SCOPE = 'accounts_auth'
# Login attempts per account (keyed digest of the email), whatever address they come from.
LOGIN_ACCOUNT_THROTTLE_SCOPE = 'accounts_login_account'
