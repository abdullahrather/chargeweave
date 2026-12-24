import type { Locale } from '@/i18n';

import type { Prices } from './api/client';

const tags: Record<Locale, string> = { en: 'en-GB', de: 'de-DE' };

/** What a station can give, such as "150 kW" or "3.7 kW". */
export function kilowatts(lang: Locale, value: number): string {
  return `${new Intl.NumberFormat(tags[lang], { maximumFractionDigits: 1 }).format(value)}\u00a0kW`;
}

function number(lang: Locale, value: number, digits: number): string {
  return new Intl.NumberFormat(tags[lang], { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);
}

export const energy = (lang: Locale, kilowattHours: number) => `${number(lang, kilowattHours, 2)}\u00a0kWh`;

export const power = (lang: Locale, watts: number) => `${number(lang, watts / 1000, 1)}\u00a0kW`;

export function percent(lang: Locale, value: number): string {
  return new Intl.NumberFormat(tags[lang], { style: 'percent', maximumFractionDigits: 0 }).format(value / 100);
}

/** Such as "12.35 kWh", with up to three decimals. */
export function quantity(lang: Locale, value: number, unit: string): string {
  return `${new Intl.NumberFormat(tags[lang], { maximumFractionDigits: 3 }).format(value)}\u00a0${unit}`;
}

/** Such as "1 h 5 min", which reads the same in both languages. */
export function duration(from: string, to: string): string {
  const minutes = Math.max(0, Math.round((Date.parse(to) - Date.parse(from)) / 60_000));
  const hours = Math.floor(minutes / 60);
  return `${hours > 0 ? `${hours}\u00a0h ` : ''}${minutes % 60}\u00a0min`;
}

/** The time of day, by the phone's clock. */
export function clock(lang: Locale, at: string): string {
  return new Intl.DateTimeFormat(tags[lang], { hour: '2-digit', minute: '2-digit' }).format(new Date(at));
}

export function dayAndTime(lang: Locale, at: string): string {
  return new Intl.DateTimeFormat(tags[lang], { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(at));
}

export function money(lang: Locale, hundredths: number, currency: string): string {
  return new Intl.NumberFormat(tags[lang], { style: 'currency', currency }).format(hundredths / 100);
}

/** A price for one unit, with as many digits as it has. */
export function unitPrice(lang: Locale, value: number, currency: string): string {
  return new Intl.NumberFormat(tags[lang], { style: 'currency', currency, maximumFractionDigits: 4 }).format(value);
}

type Times = NonNullable<Prices['parts'][number]['times']>;

/** Such as "22:00–06:00 · Sat, Sun · 1 Apr – 30 Sept", or nothing if it always counts. */
export function describeTimes(lang: Locale, times?: Times | null): string {
  if (!times) return '';
  const short = (time: string) => time.slice(0, 5);
  // The 3rd of January 2028 is a Monday.
  const weekday = (day: number) => new Intl.DateTimeFormat(tags[lang], { weekday: 'short', timeZone: 'UTC' }).format(Date.UTC(2028, 0, 3 + day));
  const date = ({ month, day }: { month: number; day: number }) =>
    new Intl.DateTimeFormat(tags[lang], { day: 'numeric', month: 'short', timeZone: 'UTC' }).format(Date.UTC(2028, month - 1, day));
  return [
    times.from_time && times.until_time && `${short(times.from_time)}–${short(times.until_time)}`,
    times.weekdays && [...times.weekdays].sort().map(weekday).join(', '),
    times.from_day && times.until_day && `${date(times.from_day)} – ${date(times.until_day)}`,
  ]
    .filter(Boolean)
    .join(' · ');
}
