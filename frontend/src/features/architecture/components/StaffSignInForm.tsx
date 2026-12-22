'use client'

import { useId, useState } from 'react'
import type { FormEvent } from 'react'

import { getMessages } from '@/shared/i18n'
import { translateCode } from '@/shared/i18n/translateCode'

import { signInStaff } from '../api/signInStaff'
import type { StaffSession } from '../model/session'

type StaffSignInFormProps = {
  onSignedIn: (session: StaffSession) => void
}

const FIELD_CLASS =
  'min-h-tap w-full rounded-md border border-border bg-surface px-3 text-text focus:outline-none focus-visible:ring-2 focus-visible:ring-magenta-60'

/** Staff credentials form; the tokens it obtains live only in the explorer's memory. */
export function StaffSignInForm({ onSignedIn }: StaffSignInFormProps) {
  const messages = getMessages().docsDiagram
  const emailId = useId()
  const passwordId = useId()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [pending, setPending] = useState(false)
  const [errorCode, setErrorCode] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPending(true)
    setErrorCode(null)
    const result = await signInStaff(email, password)
    setPending(false)
    if (result.status === 'signed_in') {
      setPassword('')
      onSignedIn(result.session)
      return
    }
    setErrorCode(result.code)
  }

  return (
    <form onSubmit={handleSubmit} className="mt-4 space-y-3 text-left" aria-label={messages.signInTitle}>
      <p>{messages.loginHint}</p>
      <div>
        <label htmlFor={emailId} className="mb-1 block text-sm font-semibold text-text">
          {messages.signInEmail}
        </label>
        <input
          id={emailId}
          type="email"
          required
          autoComplete="username"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          className={FIELD_CLASS}
        />
      </div>
      <div>
        <label htmlFor={passwordId} className="mb-1 block text-sm font-semibold text-text">
          {messages.signInPassword}
        </label>
        <input
          id={passwordId}
          type="password"
          required
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          className={FIELD_CLASS}
        />
      </div>
      {errorCode ? (
        <p role="alert" className="text-sm font-semibold text-text">
          {translateCode(errorCode)}
        </p>
      ) : null}
      <button
        type="submit"
        disabled={pending}
        className="min-h-tap w-full rounded-md bg-magenta-60 px-4 font-semibold text-on-brand hover:bg-magenta-70 focus:outline-none focus-visible:ring-2 focus-visible:ring-magenta-60 focus-visible:ring-offset-2 disabled:opacity-60"
      >
        {pending ? messages.signingIn : messages.signIn}
      </button>
    </form>
  )
}
