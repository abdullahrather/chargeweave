import type { Locale } from "@/i18n/locales";

/** Cents as people write them, with a comma or a point. Undefined for anything else. */
export function readCents(value: string): number | undefined {
  const written = value.trim().replace(",", ".");
  return /^\d{1,3}(\.\d{1,2})?$/.test(written) ? Number(written) : undefined;
}

export function writeCents(lang: Locale, cents: number): string {
  return lang === "de" ? String(cents).replace(".", ",") : String(cents);
}
