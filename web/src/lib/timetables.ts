import type { Locale } from "@/i18n/locales";
import type { Timetable } from "./api/client";

/** Monday to Sunday, in the visitor's language. */
export function weekdays(lang: Locale, style: "long" | "short"): string[] {
  const format = new Intl.DateTimeFormat(lang === "de" ? "de-DE" : "en-GB", { weekday: style, timeZone: "UTC" });
  // The first of January 2024 was a Monday.
  return Array.from({ length: 7 }, (_, number) => format.format(Date.UTC(2024, 0, 1 + number)));
}

/** What the form works with: empty for days without a departure. */
export type Draft = {
  times: string[];
  need: string;
  unit: "percent" | "kwh";
  exceptions: { day: string; time: string }[];
};

export function draftOf(timetable: Timetable | null): Draft {
  return {
    times: timetable?.leaves_at.map(clock) ?? Array(7).fill(""),
    need: String(timetable?.percent ?? timetable?.kwh ?? ""),
    unit: timetable?.kwh ? "kwh" : "percent",
    exceptions: timetable?.exceptions.map(({ day, leaves_at }) => ({ day, time: clock(leaves_at) })) ?? [],
  };
}

/** What the API takes. A need that is no number becomes one that it refuses. */
export function timetableOf({ times, need, unit, exceptions }: Draft): Timetable {
  const amount = /^\d{1,4}$/.test(need.trim()) ? Number(need) : 0;
  return {
    leaves_at: times.map((time) => time || null),
    percent: unit === "percent" ? amount : null,
    kwh: unit === "kwh" ? amount : null,
    exceptions: exceptions.filter(({ day }) => day).map(({ day, time }) => ({ day, leaves_at: time || null })),
  };
}

/** "06:30" of "06:30:00". */
export function clock(time: string | null): string {
  return time?.slice(0, 5) ?? "";
}
