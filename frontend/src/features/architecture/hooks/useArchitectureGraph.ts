'use client'

import { useCallback, useEffect, useEffectEvent, useState } from 'react'

import { REQUEST_FAILED_CODE, fetchArchitectureGraph } from '../api/fetchArchitectureGraph'
import type { GraphResult } from '../api/fetchArchitectureGraph'
import { isAuthenticationCode } from '../model/session'

export type GraphState = { status: 'loading' } | GraphResult

type GraphRequest = {
  accessToken: string | null
  attempt: number
}

/**
 * Load the graph once per request; `load` starts a new attempt with the given access token.
 * `onAuthRejected` runs when the backend rejects a token that was sent (for example, an expired
 * access token), so the caller can drop the session instead of refreshing it silently.
 */
export function useArchitectureGraph(
  onAuthRejected: () => void
): { state: GraphState, load: (accessToken: string | null) => void } {
  const [request, setRequest] = useState<GraphRequest>({ accessToken: null, attempt: 0 })
  const [state, setState] = useState<GraphState>({ status: 'loading' })
  const rejectAuth = useEffectEvent(() => onAuthRejected())

  useEffect(() => {
    const controller = new AbortController()
    fetchArchitectureGraph(request.accessToken, controller.signal)
      .then((result) => {
        if (controller.signal.aborted) {
          return
        }
        setState(result)
        if (result.status === 'error' && request.accessToken !== null && isAuthenticationCode(result.code)) {
          rejectAuth()
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setState({ status: 'error', code: REQUEST_FAILED_CODE })
        }
      })
    return () => controller.abort()
  }, [request])

  const load = useCallback((accessToken: string | null) => {
    setState({ status: 'loading' })
    setRequest((current) => ({ accessToken, attempt: current.attempt + 1 }))
  }, [])

  return { state, load }
}
