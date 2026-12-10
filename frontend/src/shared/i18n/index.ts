import ptBR from '@/shared/i18n/messages/pt-BR.json'

export const defaultLocale = 'pt-BR'

export type Locale = typeof defaultLocale
export type Messages = typeof ptBR

const catalogs: Record<Locale, Messages> = {
  'pt-BR': ptBR
}

export function getMessages(locale: Locale = defaultLocale): Messages {
  return catalogs[locale]
}
