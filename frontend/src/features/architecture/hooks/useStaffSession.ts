'use client'

import { useEffect, useState } from 'react'

import { revokeStaffSession } from '../api/signOutStaff'
import type { StaffSession } from '../model/session'

/**
 * Hold the staff session in memory and revoke its refresh token when it ends: on `end`, and
 * best effort when the page is hidden for unload or the back/forward cache.
 */
export function useStaffSession(): {
  session: StaffSession | null
  start: (session: StaffSession) => void
  end: () => void
} {
  const [session, setSession] = useState<StaffSession | null>(null)

  useEffect(() => {
    if (!session) {
      return
    }
    const { refreshToken } = session
    const handlePageHide = () => {
      void revokeStaffSession(refreshToken, { keepalive: true })
    }
    window.addEventListener('pagehide', handlePageHide)
    return () => window.removeEventListener('pagehide', handlePageHide)
  }, [session])

  const end = () => {
    if (session) {
      void revokeStaffSession(session.refreshToken)
    }
    setSession(null)
  }

  return { session, start: setSession, end }
}
