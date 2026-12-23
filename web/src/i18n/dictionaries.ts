import { de } from "./de";
import { en, type Dictionary } from "./en";
import type { Locale } from "./locales";

export type { Dictionary };

const dictionaries: Record<Locale, Dictionary> = { en, de };

export function getDictionary(locale: Locale): Dictionary {
  return dictionaries[locale];
}

/** Puts values into a text, such as "Role of {name}". */
export function fill(template: string, values: Record<string, string>): string {
  return template.replace(/\{(\w+)\}/g, (whole, key: string) => values[key] ?? whole);
}
