/**
 * Staff sign-out for the explorer. Next.js rewrites this path to the backend logout endpoint
 * (`next.config.ts`); without the trailing slash, which Next.js would redirect away.
 */
export const STAFF_LOGOUT_PATH = '/api/v1/accounts/auth/logout'

type RevokeOptions = {
  /** Let the request outlive the page, for revocation during `pagehide`. */
  keepalive?: boolean
}

/**
 * Revoke a staff refresh token, best effort. Failures are ignored: the caller drops the tokens
 * from memory either way, and an already revoked or expired token needs no further action.
 */
export async function revokeStaffSession(refreshToken: string, options: RevokeOptions = {}): Promise<void> {
  try {
    await fetch(STAFF_LOGOUT_PATH, {
      method: 'POST',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshToken }),
      cache: 'no-store',
      keepalive: options.keepalive ?? false
    })
  } catch {
    // Network failures are silent; the refresh token still expires on the server.
  }
}
