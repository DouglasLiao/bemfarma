import { getMessages } from '@/shared/i18n'

import { statusLabel, vocabularyLabel } from '../model/labels'
import type { MetadataRecord, MetadataValue } from '../model/types'

function isRecordValue(value: MetadataValue): value is MetadataRecord {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function inline(value: MetadataValue, yes: string, no: string): string {
  if (value === null) {
    return '—'
  }
  if (typeof value === 'boolean') {
    return value ? yes : no
  }
  if (Array.isArray(value)) {
    return value.map((item) => inline(item, yes, no)).join(', ')
  }
  if (isRecordValue(value)) {
    return Object.entries(value)
      .filter(([, item]) => item !== null)
      .map(([key, item]) => `${key}: ${inline(item, yes, no)}`)
      .join(' · ')
  }
  return String(value)
}

const STATUS_KEY = 'status'

function MetadataEntry({ name, value }: { name: string, value: MetadataValue }) {
  const messages = getMessages().docsDiagram
  if (name === STATUS_KEY && typeof value === 'string') {
    return <span className="text-sm">{statusLabel(messages, value)}</span>
  }
  if (Array.isArray(value) && value.some(isRecordValue)) {
    return (
      <ul className="space-y-1">
        {value.map((item, index) => (
          <li key={index} className="break-words rounded-sm bg-surface-2 px-2 py-1 font-mono text-xs">
            {inline(item, messages.yes, messages.no)}
          </li>
        ))}
      </ul>
    )
  }
  if (isRecordValue(value)) {
    return <MetadataView metadata={value} />
  }
  return <span className="break-words font-mono text-xs">{inline(value, messages.yes, messages.no)}</span>
}

/** Generic, escaped rendering of repository-derived metadata; never interpreted as HTML. */
export function MetadataView({ metadata }: { metadata: MetadataRecord }) {
  const messages = getMessages().docsDiagram
  const entries = Object.entries(metadata).filter(
    ([, value]) => value !== null && !(Array.isArray(value) && value.length === 0)
  )
  if (entries.length === 0) {
    return null
  }
  return (
    <dl className="space-y-2">
      {entries.map(([key, value]) => (
        <div key={key}>
          <dt className="text-xs font-semibold text-text-muted">{vocabularyLabel(messages.metadataKeys, key)}</dt>
          <dd className="text-sm text-text">
            <MetadataEntry name={key} value={value} />
          </dd>
        </div>
      ))}
    </dl>
  )
}
