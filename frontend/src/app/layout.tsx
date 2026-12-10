import type { Metadata } from 'next'
import type { ReactNode } from 'react'

import { defaultLocale, getMessages } from '@/shared/i18n'

import '@/shared/theme/tokens.css'
import './globals.css'

const messages = getMessages()

export const metadata: Metadata = {
  title: messages.app.name,
  description: messages.app.description
}

type RootLayoutProps = {
  children: ReactNode
}

export default function RootLayout({ children }: RootLayoutProps) {
  return (
    <html lang={defaultLocale}>
      <body>{children}</body>
    </html>
  )
}
