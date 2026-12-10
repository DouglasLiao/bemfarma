import type { Metadata } from 'next'

import { ArchitectureExplorer } from '@/features/architecture'
import { getMessages } from '@/shared/i18n'

const messages = getMessages()

export const metadata: Metadata = {
  title: `${messages.docsDiagram.pageTitle} · ${messages.app.name}`,
  robots: { index: false, follow: false }
}

/** Access is enforced by the backend endpoint that serves the graph (staff only). */
export default function DocsDiagramPage() {
  return <ArchitectureExplorer />
}
