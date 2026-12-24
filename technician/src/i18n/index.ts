import { getLocales } from 'expo-localization';

import de from './de';
import en, { type Dictionary } from './en';

export type Locale = 'en' | 'de';

/** The phone's language, if the app speaks it; English otherwise. */
export function deviceLocale(): Locale {
  return getLocales()[0]?.languageCode === 'de' ? 'de' : 'en';
}

export function useText(): { t: Dictionary; lang: Locale } {
  const lang = deviceLocale();
  return { t: lang === 'de' ? de : en, lang };
}

/** Puts values where a text has {names}. */
export function fill(text: string, values: Record<string, string | number>): string {
  return text.replace(/\{(\w+)\}/g, (all, name: string) => String(values[name] ?? all));
}

export const plural = (texts: { one: string; other: string }, count: number) => fill(count === 1 ? texts.one : texts.other, { count });

export type { Dictionary };
