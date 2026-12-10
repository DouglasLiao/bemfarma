import { isRecord } from '../model/parseGraph'

/**
 * Staff sign-in for the explorer. Next.js rewrites this path to the backend login endpoint
 * (`next.config.ts`); without the trailing slash, which Next.js would redirect away.
 */
export const STAFF_LOGIN_PATH = '/api/v1/accounts/auth/login'

const REQUEST_FAILED_CODE = 'error.request_failed'

export type SignInResult =
  | { status: 'signed_in', accessToken: string }
  | { status: 'error', code: string }

async function readBody(response: Response): Promise<unknown> {
  try {
    return await response.json()
  } catch {
    return null
  }
}

/** Exchange staff credentials for an access token, kept only in memory by the caller. */
export async function signInStaff(email: string, password: string): Promise<SignInResult> {
  let response: Response
  try {
    response = await fetch(STAFF_LOGIN_PATH, {
      method: 'POST',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
      cache: 'no-store'
    })
  } catch {
    return { status: 'error', code: REQUEST_FAILED_CODE }
  }
  const body = await readBody(response)
  const detail = isRecord(body) && typeof body.detail === 'string' ? body.detail : null
  if (!response.ok) {
    return { status: 'error', code: detail ?? REQUEST_FAILED_CODE }
  }
  const data = isRecord(body) && isRecord(body.data) ? body.data : null
  const accessToken = data && typeof data.access_token === 'string' ? data.access_token : null
  return accessToken ? { status: 'signed_in', accessToken } : { status: 'error', code: REQUEST_FAILED_CODE }
}
