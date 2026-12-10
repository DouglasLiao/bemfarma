import { isRecord, parseGraph } from '../model/parseGraph'
import type { ArchitectureGraph } from '../model/types'

/** Proxied to the backend by next.config.ts; the staff access token authorizes the request. */
export const ARCHITECTURE_DATA_PATH = '/docs-diagram/data.json'

export const UNAVAILABLE_CODE = 'error.docs_diagram_unavailable'
export const REQUEST_FAILED_CODE = 'error.request_failed'

export type GraphResult =
  | { status: 'ready', graph: ArchitectureGraph }
  | { status: 'error', code: string }

async function readBody(response: Response): Promise<unknown> {
  try {
    return await response.json()
  } catch {
    return null
  }
}

export async function fetchArchitectureGraph(
  accessToken: string | null,
  signal: AbortSignal
): Promise<GraphResult> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`
  }
  let response: Response
  try {
    response = await fetch(ARCHITECTURE_DATA_PATH, {
      headers,
      cache: 'no-store',
      signal
    })
  } catch (error) {
    if (signal.aborted) {
      throw error
    }
    return { status: 'error', code: REQUEST_FAILED_CODE }
  }
  const body = await readBody(response)
  const detail = isRecord(body) && typeof body.detail === 'string' ? body.detail : null
  if (!response.ok) {
    return { status: 'error', code: detail ?? REQUEST_FAILED_CODE }
  }
  const graph = isRecord(body) ? parseGraph(body.data) : null
  return graph ? { status: 'ready', graph } : { status: 'error', code: UNAVAILABLE_CODE }
}
