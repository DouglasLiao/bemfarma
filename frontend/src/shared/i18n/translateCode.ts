import { getMessages } from '@/shared/i18n'
import type { Messages } from '@/shared/i18n'

const ERROR_PREFIX = 'error.'
const SUCCESS_PREFIX = 'success.'

/**
 * Translate a backend `detail` code (`error.<context>_<detail>` or `success.<context>_<detail>`).
 * Unknown error codes fall back to a generic message so users never see raw codes.
 */
export function translateCode(code: string, messages: Messages = getMessages()): string {
  if (code.startsWith(SUCCESS_PREFIX)) {
    const successes: Readonly<Record<string, string>> = messages.success
    return successes[code.slice(SUCCESS_PREFIX.length)] ?? messages.success.done
  }
  const errors: Readonly<Record<string, string>> = messages.error
  const key = code.startsWith(ERROR_PREFIX) ? code.slice(ERROR_PREFIX.length) : ''
  return errors[key] ?? messages.error.request_failed
}
