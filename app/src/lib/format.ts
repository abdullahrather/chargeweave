import type { Locale } from '@/i18n';

import type { Prices } from './api/client';

const tags: Record<Locale, string> = { en: 'en-GB', de: 'de-DE' };

/** What a station can give, such as "150 kW" or "3.7 kW". */
export function kilowatts(lang: Locale, value: number): string {
  return `${new Intl.NumberFormat(tags[lang], { maximumFractionDigits: 1 }).format(value)}\u00a0kW`;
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
  const clock = (time: string) => time.slice(0, 5);
  // The 3rd of January 2028 is a Monday.
  const weekday = (day: number) => new Intl.DateTimeFormat(tags[lang], { weekday: 'short', timeZone: 'UTC' }).format(Date.UTC(2028, 0, 3 + day));
  const date = ({ month, day }: { month: number; day: number }) =>
    new Intl.DateTimeFormat(tags[lang], { day: 'numeric', month: 'short', timeZone: 'UTC' }).format(Date.UTC(2028, month - 1, day));
  return [
    times.from_time && times.until_time && `${clock(times.from_time)}–${clock(times.until_time)}`,
    times.weekdays && [...times.weekdays].sort().map(weekday).join(', '),
    times.from_day && times.until_day && `${date(times.from_day)} – ${date(times.until_day)}`,
  ]
    .filter(Boolean)
    .join(' · ');
}
