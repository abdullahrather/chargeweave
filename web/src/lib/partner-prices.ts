import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { PartnerTariff } from "./api/client";
import type { Kind } from "./price-drafts";
import { clock, weekdays } from "./timetables";
import { amps, kilowatts, quantity, spent } from "./units";

type Price = PartnerTariff["prices"][number];
export type Limits = NonNullable<Price["limits"]>;

/** Our own prices have the same kinds under other names. */
export const KINDS: Record<Price["kind"], Kind> = { energy: "energy", charging_time: "charging", parking_time: "idle", flat: "start" };

const DAYS = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"];
const DAY = 86_400_000;

/** When a partner's price counts, such as "08:00–20:00 · Sat, Sun · up to 22 kW", or nothing if it always does. */
export function describeLimits(t: Dictionary, lang: Locale, limits?: Limits | null): string {
  if (!limits) return "";
  const e = t.elsewhere;
  const between = <T>(least: T | null | undefined, most: T | null | undefined, say: (value: T) => string, upTo = e.upTo) => {
    const [from, to] = [least ?? undefined, most ?? undefined].map((value) => value !== undefined && say(value));
    if (from && to) return `${from}–${to}`;
    return from ? fill(e.from, { value: from }) : to && fill(upTo, { value: to });
  };
  const names = weekdays(lang, "short");
  const date = (at: number) => new Intl.DateTimeFormat(lang === "de" ? "de-DE" : "en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(at);
  // In OCPI the end is the first day on which it doesn't count any more.
  const [first, last] = [limits.start_date && Date.parse(limits.start_date), limits.end_date && Date.parse(limits.end_date) - DAY];
  return [
    limits.reservation && e.reserved,
    between(limits.start_time, limits.end_time, clock, e.until),
    DAYS.flatMap((day, number) => ((limits.day_of_week as string[] | undefined)?.includes(day) ? [names[number]] : [])).join(", "),
    first && last ? `${date(first)} – ${date(last)}` : between(first || null, last || null, date, e.until),
    between(limits.min_kwh, limits.max_kwh, (value) => quantity(lang, value, "kWh")),
    between(limits.min_power, limits.max_power, (value) => kilowatts(lang, value)),
    between(limits.min_current, limits.max_current, (value) => amps(lang, value)),
    between(limits.min_duration, limits.max_duration, spent),
  ]
    .filter(Boolean)
    .join(" · ");
}
