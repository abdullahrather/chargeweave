import type { Locale } from "@/i18n/locales";
import type { Report, Usage, UsageStep } from "./api/client";

const DAY = 86_400_000;
export const MOST_DAYS = 366;

export type Period = { first: string; last: string; step: UsageStep };

/** Days are such as "2027-01-08". */
export function daysLater(day: string, count: number): string {
  return new Date(Date.parse(day) + count * DAY).toISOString().slice(0, 10);
}

/** How many days there are, with the first and the last. */
export function daysIn({ first, last }: Pick<Period, "first" | "last">): number {
  return (Date.parse(last) - Date.parse(first)) / DAY + 1;
}

function isDay(day: string): boolean {
  return /^20\d\d-\d\d-\d\d$/.test(day) && !Number.isNaN(Date.parse(day)) && daysLater(day, 0) === day;
}

/** What was asked for, as far as there can be a report on it. Otherwise the last 30 days. */
export function chosenPeriod(asked: { first: string; last: string; step: string }, today: string): Period {
  const last = isDay(asked.last) && asked.last < today ? asked.last : today;
  let first = isDay(asked.first) && asked.first <= last ? asked.first : daysLater(last, -29);
  if (daysIn({ first, last }) > MOST_DAYS) first = daysLater(last, 1 - MOST_DAYS);
  const days = daysIn({ first, last });
  const step = asked.step === "day" || asked.step === "week" || asked.step === "month" ? asked.step : days <= 31 ? "day" : days <= 183 ? "week" : "month";
  return { first, last, step };
}

/** The last day of each part of the report. Each goes up to the next one. */
export function endsOf(begins: string[], last: string): string[] {
  return begins.map((_, i) => (i + 1 < begins.length ? daysLater(begins[i + 1], -1) : last));
}

/** Which of so many bars have their name below: at most four, so that they fit on a phone, or all of a year's months. */
export function ticksOf(count: number, step: UsageStep): boolean[] {
  const every = step === "month" ? 1 : Math.ceil(count / 4);
  // A long name at the right end would stick out.
  return Array.from({ length: count }, (_, i) => i % every === 0 && (step === "month" || count === 1 || (i + 0.5) / count < 0.93));
}

/** Such as "+12%". Nothing can be said if there was nothing before. */
export function change(lang: Locale, now: number, before: number): string | undefined {
  if (before <= 0) return undefined;
  return new Intl.NumberFormat(lang, { style: "percent", maximumFractionDigits: 0, signDisplay: "exceptZero" }).format(now / before - 1);
}

export type SiteInReport = { id: string; name: string; usage: Usage; earned: { currency: string; net: number }[]; uptime: string | null };

/** Everything about each site: those with the most energy first, then those that earned something or were only there. */
export function sitesOf({ sites, revenue, uptime }: Pick<Report, "sites" | "revenue" | "uptime">): SiteInReport[] {
  const found = new Map<string, SiteInReport>();
  const site = (id: string, name: string) => {
    const known = found.get(id) ?? { id, name, usage: { sessions: 0, energy_wh: 0, returned_wh: 0, connected_seconds: 0 }, earned: [], uptime: null };
    found.set(id, known);
    return known;
  };
  for (const one of sites) site(one.site_id, one.site).usage = one;
  for (const { currency, sites } of revenue ?? []) for (const one of sites) site(one.site_id, one.site).earned.push({ currency, net: one.total - one.tax });
  for (const one of uptime.sites) site(one.site_id, one.site).uptime = one.percent;
  return [...found.values()];
}
