import { expect, it } from "vitest";
import { getDictionary } from "@/i18n/dictionaries";
import { describeLimits, type Limits } from "./partner-prices";

const say = (limits: Partial<Limits>, lang: "en" | "de" = "en") =>
  describeLimits(getDictionary(lang), lang, { day_of_week: [], ...limits }).replaceAll("\u00a0", " ");

it.each<[Partial<Limits>, string]>([
  [{}, ""],
  [{ start_time: "08:00:00", end_time: "20:00:00", day_of_week: ["SUNDAY", "SATURDAY"] }, "08:00–20:00 · Sat, Sun"],
  [{ end_time: "06:30:00" }, "until 06:30"],
  [{ start_date: "2027-01-01", end_date: "2027-04-01" }, "1 Jan 2027 – 31 Mar 2027"],
  [{ start_date: "2027-01-01" }, "from 1 Jan 2027"],
  [{ end_date: "2027-04-01" }, "until 31 Mar 2027"],
  [{ min_kwh: 0, max_kwh: 20 }, "0 kWh–20 kWh"],
  [{ max_power: 22, min_current: 16 }, "up to 22 kW · from 16 A"],
  [{ min_duration: 5400 }, "from 1 h 30 min"],
  [{ reservation: "RESERVATION" }, "while it is reserved"],
])("says when %j counts", (limits, text) => {
  expect(say(limits)).toBe(text);
});

it("says it in German", () => {
  expect(say({ start_time: "08:00:00", day_of_week: ["MONDAY"], max_power: 3.7 }, "de")).toBe("ab 08:00 · Mo · bis 3,7 kW");
});

it("needs no limits", () => {
  expect(describeLimits(getDictionary("en"), "en", null)).toBe("");
});
