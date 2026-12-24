import type { Locale } from "@/i18n/locales";
import type { Prices } from "./api/client";
import { clock, weekdays } from "./timetables";

type Part = Prices["parts"][number];
export type Times = NonNullable<Part["times"]>;
export type Kind = Part["kind"];

/** A price as it is typed. Empty fields mean that it doesn't matter. */
export type DraftPart = {
  key: number;
  kind: Kind;
  price: string;
  from: string;
  until: string;
  days: boolean[];
  /** Such as "4-1" for the first of April. */
  fromDay: string;
  untilDay: string;
};
export type Draft = { currency: Prices["currency"]; tax: string; free: string; parts: DraftPart[] };

const EVERY_DAY = Array<boolean>(7).fill(true);

export function newPart(key: number, kind: Kind = "energy"): DraftPart {
  return { key, kind, price: "", from: "", until: "", days: EVERY_DAY, fromDay: "", untilDay: "" };
}

/** Without any prices yet, one for a kWh to begin with. */
export function draftOf(prices?: Prices): Draft {
  if (!prices) return { currency: "EUR", tax: "19", free: "", parts: [newPart(0)] };
  const date = (day?: { month: number; day: number } | null) => (day ? `${day.month}-${day.day}` : "");
  return {
    currency: prices.currency,
    tax: String(Number(prices.tax_percent)),
    free: prices.idle_free_minutes ? String(prices.idle_free_minutes) : "",
    parts: prices.parts.map(({ kind, price, times }, key) => ({
      key,
      kind,
      price: String(Number(price)),
      from: clock(times?.from_time ?? null),
      until: clock(times?.until_time ?? null),
      days: EVERY_DAY.map((_, day) => times?.weekdays?.includes(day) ?? true),
      fromDay: date(times?.from_day),
      untilDay: date(times?.until_day),
    })),
  };
}

/** Digits with a comma or a point, as people write them. */
export function readNumber(value: string): number | undefined {
  const text = value.trim().replace(",", ".");
  return /^\d+(\.\d+)?$/.test(text) ? Number(text) : undefined;
}

/** Those that can't be sent as they are: the keys of the parts, "tax" and "free". */
export type Wrong = Set<number | "tax" | "free">;

export function pricesOf(draft: Draft): { prices?: Prices; wrong: Wrong } {
  const wrong: Wrong = new Set();
  const tax = readNumber(draft.tax);
  if (tax === undefined || tax > 100) wrong.add("tax");
  const free = draft.free.trim() ? readNumber(draft.free) : 0;
  if (free === undefined || free > 1440 || !Number.isInteger(free)) wrong.add("free");
  const parts = draft.parts.map((part): Part => {
    const price = readNumber(part.price);
    const { from, until, fromDay, untilDay } = part;
    const quarters = [from, until].every((time) => !time || Number(time.slice(3)) % 15 === 0);
    const dates = [fromDay, untilDay].map(readDay);
    if (
      price === undefined ||
      price > 10_000 ||
      Math.abs(price * 1e4 - Math.round(price * 1e4)) > 1e-6 ||
      !from !== !until ||
      (from && from === until) ||
      !quarters ||
      !part.days.includes(true) ||
      !fromDay !== !untilDay ||
      dates.includes(undefined)
    ) {
      wrong.add(part.key);
    }
    return {
      kind: part.kind,
      price: String(price ?? 0),
      times: {
        from_time: from || null,
        until_time: until || null,
        weekdays: part.days.every(Boolean) ? null : part.days.flatMap((on, day) => (on ? [day] : [])),
        from_day: dates[0] ?? null,
        until_day: dates[1] ?? null,
      },
    };
  });
  if (wrong.size > 0 || free === undefined) return { wrong };
  return { wrong, prices: { currency: draft.currency, tax_percent: String(tax), idle_free_minutes: free, parts } };
}

/** Null for none, undefined for a day that no year has. */
function readDay(value: string): { month: number; day: number } | null | undefined {
  if (!value) return null;
  const [month, day] = value.split("-").map(Number);
  // A leap year.
  const date = new Date(Date.UTC(2028, month - 1, day));
  return date.getUTCMonth() === month - 1 && date.getUTCDate() === day ? { month, day } : undefined;
}

/** Such as "22:00–06:00 · Sat, Sun · 1 Apr – 30 Sept", or nothing if it always counts. */
export function describeTimes(lang: Locale, times?: Times | null): string {
  if (!times) return "";
  const names = weekdays(lang, "short");
  const date = ({ month, day }: { month: number; day: number }) =>
    new Intl.DateTimeFormat(lang === "de" ? "de-DE" : "en-GB", { day: "numeric", month: "short", timeZone: "UTC" }).format(Date.UTC(2028, month - 1, day));
  return [
    times.from_time && times.until_time && `${clock(times.from_time)}–${clock(times.until_time)}`,
    times.weekdays && [...times.weekdays].sort().map((day) => names[day]).join(", "),
    times.from_day && times.until_day && `${date(times.from_day)} – ${date(times.until_day)}`,
  ]
    .filter(Boolean)
    .join(" · ");
}

/** The version that counts at a moment. They come with the newest first. */
export function countsAt<T extends { valid_from: string }>(versions: T[], now: number): T | undefined {
  return versions.find(({ valid_from }) => Date.parse(valid_from) <= now);
}
