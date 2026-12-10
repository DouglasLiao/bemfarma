import { getMessages } from '@/shared/i18n'

export default function HomePage() {
  const messages = getMessages()

  return (
    <main className="mx-auto max-w-3xl p-6">
      <h1 className="text-3xl font-bold">{messages.home.title}</h1>
      <p className="mt-2">{messages.home.subtitle}</p>
    </main>
  )
}
