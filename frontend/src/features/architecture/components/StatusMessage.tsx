import type { ReactNode } from 'react'

type StatusMessageProps = {
  role: 'status' | 'alert'
  title: string
  children?: ReactNode
}

export function StatusMessage({ role, title, children }: StatusMessageProps) {
  return (
    <div className="mx-auto mt-16 max-w-xl rounded-lg border border-border bg-surface p-6 text-center shadow-card" role={role}>
      <p className="text-h3 font-semibold text-text">{title}</p>
      {children ? <div className="mt-3 text-sm text-text-muted">{children}</div> : null}
    </div>
  )
}
