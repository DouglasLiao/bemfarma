'use client'

import { useCallback, useEffect, useState } from 'react'

import { REQUEST_FAILED_CODE, fetchArchitectureGraph } from '../api/fetchArchitectureGraph'
import type { GraphResult } from '../api/fetchArchitectureGraph'

export type GraphState = { status: 'loading' } | GraphResult

/**
 * Load the graph once per attempt and access token; `retry` starts a new attempt after an error.
 */
export function useArchitectureGraph(accessToken: string | null): { state: GraphState, retry: () => void } {
  const [attempt, setAttempt] = useState(0)
  const [state, setState] = useState<GraphState>({ status: 'loading' })

  useEffect(() => {
    const controller = new AbortController()
    fetchArchitectureGraph(accessToken, controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) {
          setState(result)
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setState({ status: 'error', code: REQUEST_FAILED_CODE })
        }
      })
    return () => controller.abort()
  }, [attempt, accessToken])

  const retry = useCallback(() => {
    setState({ status: 'loading' })
    setAttempt((value) => value + 1)
  }, [])

  return { state, retry }
}
