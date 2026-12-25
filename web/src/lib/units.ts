import type { Locale } from "@/i18n/locales";

const tags: Record<Locale, string> = { en: "en-GB", de: "de-DE" };

function number(lang: Locale, value: number, digits: number): string {
  return new Intl.NumberFormat(tags[lang], { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);
}

export function energy(lang: Locale, wattHours: number): string {
  return `${number(lang, wattHours / 1000, 2)}\u00a0kWh`;
}

/** What a station can give, such as "150 kW" or "3.7 kW". */
export function kilowatts(lang: Locale, value: number): string {
  return `${new Intl.NumberFormat(tags[lang], { maximumFractionDigits: 1 }).format(value)}\u00a0kW`;
}

export function power(lang: Locale, watts: number): string {
  return `${number(lang, watts / 1000, 1)}\u00a0kW`;
}

/** Such as "4.1–7.4 kW", or one number if both are the same. */
export function powerRange(lang: Locale, least: number, most: number): string {
  const [from, to] = [number(lang, least / 1000, 1), power(lang, most)];
  return power(lang, least) === to ? to : `${from}–${to}`;
}

export function percent(lang: Locale, value: number): string {
  return new Intl.NumberFormat(tags[lang], { style: "percent", maximumFractionDigits: 0 }).format(value / 100);
}

/** Such as "1 h 5 min", which reads the same in both languages. */
export function duration(from: string, to: string): string {
  const minutes = Math.max(0, Math.round((Date.parse(to) - Date.parse(from)) / 60_000));
  const hours = Math.floor(minutes / 60);
  return `${hours > 0 ? `${hours}\u00a0h ` : ""}${minutes % 60}\u00a0min`;
}

/** How long something took altogether, such as "26 h 5 min". */
export function spent(seconds: number): string {
  if (seconds > 0 && seconds < 60) return "< 1\u00a0min";
  return duration(new Date(0).toISOString(), new Date(Math.floor(seconds / 60) * 60_000).toISOString());
}

/** Such as "99.73%", from what the API has rounded down already. */
export function uptimePercent(lang: Locale, percent: string | null): string {
  if (percent === null) return "–";
  return new Intl.NumberFormat(tags[lang], { style: "percent", minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Number(percent) / 100);
}

/** The day of a moment, in UTC. */
export function day(lang: Locale, at: string): string {
  return new Intl.DateTimeFormat(tags[lang], { dateStyle: "medium", timeZone: "UTC" }).format(new Date(at));
}

/** Such as "4–10 January 2027", or one day if both are the same. Days are such as "2027-01-08". */
export function dayRange(lang: Locale, first: string, last: string): string {
  return new Intl.DateTimeFormat(tags[lang], { dateStyle: "long", timeZone: "UTC" }).formatRange(Date.parse(first), Date.parse(last));
}

/** Such as "8 Jan", from "2027-01-08". */
export function shortDay(lang: Locale, day: string): string {
  return new Intl.DateTimeFormat(tags[lang], { day: "numeric", month: "short", timeZone: "UTC" }).format(Date.parse(day));
}

export function amps(lang: Locale, value: number): string {
  return `${new Intl.NumberFormat(tags[lang], { maximumFractionDigits: 1 }).format(value)}\u00a0A`;
}

export function euros(lang: Locale, value: number): string {
  return new Intl.NumberFormat(tags[lang], { style: "currency", currency: "EUR" }).format(value);
}

/** Such as "January 2027", from "2027-01". */
export function monthName(lang: Locale, month: string): string {
  return new Intl.DateTimeFormat(tags[lang], { month: "long", year: "numeric", timeZone: "UTC" }).format(Date.parse(`${month}-01`));
}

/** The month of a moment, by the clock in Germany. */
export function monthOf(lang: Locale, at: string): string {
  return new Intl.DateTimeFormat(tags[lang], { month: "long", year: "numeric", timeZone: "Europe/Berlin" }).format(new Date(at));
}

/** An amount in hundredths of its currency. */
export function money(lang: Locale, hundredths: number, currency: string): string {
  return new Intl.NumberFormat(tags[lang], { style: "currency", currency }).format(hundredths / 100);
}

/** Such as "12.35 kWh". */
export function quantity(lang: Locale, value: number, unit: string): string {
  return `${new Intl.NumberFormat(tags[lang], { maximumFractionDigits: 3 }).format(value)}\u00a0${unit}`;
}

/** A price for one of something, with up to four decimals. */
export function unitPrice(lang: Locale, value: number, currency: string): string {
  return new Intl.NumberFormat(tags[lang], { style: "currency", currency, maximumFractionDigits: 4 }).format(value);
}

/** Such as "8.13 ct/kWh". Exchanges count in euros per MWh. */
export function price(lang: Locale, eurosPerMwh: number): string {
  return `${number(lang, eurosPerMwh / 10, 2)}\u00a0ct/kWh`;
}
