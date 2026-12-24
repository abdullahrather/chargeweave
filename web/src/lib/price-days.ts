import type { Price } from "./api/client";

export const QUARTER = 15 * 60_000;
// Prices are for days in Germany, wherever the visitor is.
export const MARKET = "Europe/Berlin";

const date = new Intl.DateTimeFormat("en-CA", { timeZone: MARKET, dateStyle: "short" });
const clock = new Intl.DateTimeFormat("en-GB", { timeZone: MARKET, hour: "2-digit", minute: "2-digit" });

/** Such as "13:45", the same in both languages. */
export function timeOf(at: number): string {
  return clock.format(at);
}

/** The prices of today and tomorrow. */
export function days(prices: Price[], now: number): { today: Price[]; tomorrow: Price[] } {
  const today = date.format(now);
  const of = (wanted: (day: string) => boolean) => prices.filter(({ starts_at }) => wanted(date.format(Date.parse(starts_at))));
  return { today: of((day) => day === today), tomorrow: of((day) => day > today) };
}

/** The price that counts now. */
export function current(prices: Price[], now: number): Price | undefined {
  return prices.find(({ starts_at }) => Date.parse(starts_at) <= now && now < Date.parse(starts_at) + QUARTER);
}

/** The four quarters in a row that cost least on average, from the one that is going on. */
export function cheapestHour(prices: Price[], now: number): { starts: number; ends: number; price: number } | undefined {
  const left = prices.filter(({ starts_at }) => Date.parse(starts_at) + QUARTER > now);
  let best: { starts: number; ends: number; price: number } | undefined;
  for (let i = 0; i + 4 <= left.length; i++) {
    const starts = Date.parse(left[i].starts_at);
    if (Date.parse(left[i + 3].starts_at) !== starts + 3 * QUARTER) continue;
    const price = mean(left.slice(i, i + 4));
    if (!best || price < best.price) best = { starts, ends: starts + 4 * QUARTER, price };
  }
  return best;
}

export function mean(prices: Price[]): number {
  return prices.reduce((sum, { euros_per_mwh }) => sum + euros_per_mwh, 0) / prices.length;
}

/** Such as "2027-01-08". */
export function todayInGermany(now: Date): string {
  return date.format(now);
}
