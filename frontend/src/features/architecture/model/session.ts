/**
 * Staff tokens for the explorer. They live only in React memory, never in Web Storage or cookies,
 * so a reload or a closed tab drops them; the refresh token is revoked on sign-out and on pagehide.
 */
export type StaffSession = {
  accessToken: string
  refreshToken: string
}

/** Backend codes that mean the explorer needs a new staff sign-in. */
const AUTHENTICATION_CODES: ReadonlySet<string> = new Set([
  'error.not_authenticated',
  'error.forbidden',
  'error.auth_token_invalid',
  'error.auth_token_expired'
])

export function isAuthenticationCode(code: string): boolean {
  return AUTHENTICATION_CODES.has(code)
}
