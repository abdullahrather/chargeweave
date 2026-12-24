import { expect, it } from "vitest";
import { cheapestHour, current, days, mean, QUARTER, timeOf } from "./price-days";

/** A price for every quarter of an hour. */
const from = (start: string, values: number[]) =>
  values.map((euros_per_mwh, i) => ({ starts_at: new Date(Date.parse(start) + i * QUARTER).toISOString(), euros_per_mwh }));

it("splits the days at midnight in Germany", () => {
  const now = Date.parse("2026-12-24T22:50:00Z");
  const prices = from("2026-12-24T22:30:00Z", [1, 2, 3, 4]);
  const { today, tomorrow } = days(prices, now);
  expect(today.map((price) => price.euros_per_mwh)).toEqual([1, 2]);
  expect(tomorrow.map((price) => price.euros_per_mwh)).toEqual([3, 4]);
  expect(timeOf(Date.parse(tomorrow[0].starts_at))).toBe("00:00");
  expect(current(prices, now)?.euros_per_mwh).toBe(2);
  expect(current(prices, now + 86_400_000)).toBeUndefined();
});

it("finds the cheapest hour that isn't over", () => {
  const start = "2026-12-24T10:00:00Z";
  const prices = from(start, [0, 0, 0, 0, 90, 20, 10, -10, 20, 80]);
  const at = (quarters: number) => Date.parse(start) + quarters * QUARTER;
  expect(cheapestHour(prices, at(0))).toEqual({ starts: at(0), ends: at(4), price: 0 });
  expect(cheapestHour(prices, at(4))).toEqual({ starts: at(5), ends: at(9), price: 10 });
  expect(cheapestHour(prices, at(8))).toBeUndefined();
  // Not across a gap.
  expect(cheapestHour([...prices.slice(0, 2), ...prices.slice(4, 6)], at(0))).toBeUndefined();
  expect(mean(prices.slice(4, 6))).toBe(55);
});
