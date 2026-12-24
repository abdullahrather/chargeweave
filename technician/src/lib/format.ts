import type { Locale } from '@/i18n';

const tags: Record<Locale, string> = { en: 'en-GB', de: 'de-DE' };

/** A calendar day such as "2026-12-24". */
export const day = (lang: Locale, value: string) =>
  new Intl.DateTimeFormat(tags[lang], { dateStyle: 'medium', timeZone: 'UTC' }).format(new Date(`${value}T00:00:00Z`));

export const dayAndTime = (lang: Locale, at: string) =>
  new Intl.DateTimeFormat(tags[lang], { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(at));

/** A number as somebody would type it. */
export const typed = (lang: Locale, value: number) => (lang === 'de' ? String(value).replace('.', ',') : String(value));
