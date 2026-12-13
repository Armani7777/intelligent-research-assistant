import { createI18n } from 'vue-i18n'
import en from '@/locales/en'

export const i18n = createI18n({
  legacy: false, locale: 'en', fallbackLocale: 'en', messages: { en },
  datetimeFormats: { en: { short: { year: 'numeric', month: 'short', day: 'numeric' }, long: { year: 'numeric', month: 'long', day: 'numeric', hour: '2-digit', minute: '2-digit' } } },
})
