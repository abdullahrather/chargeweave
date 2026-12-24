import { expect, it } from "vitest";
import { countsAt, describeTimes, draftOf, newPart, pricesOf, readNumber } from "./price-drafts";

const night = { from_time: "22:00:00", until_time: "06:00:00", weekdays: [5, 6], from_day: { month: 4, day: 1 }, until_day: { month: 9, day: 30 } };

it("reads numbers as people write them", () => {
  expect(["0,49", " 0.49 ", "12", "", "1.2.3", "-1", "1e3", "0,"].map(readNumber)).toEqual([0.49, 0.49, 12, undefined, undefined, undefined, undefined, undefined]);
});

it("keeps prices as they are when nothing is changed", () => {
  const prices = {
    currency: "CHF" as const,
    tax_percent: "8.1",
    idle_free_minutes: 30,
    parts: [
      { kind: "energy" as const, price: "0.29", times: night },
      { kind: "start" as const, price: "0.35", times: { from_time: null, until_time: null, weekdays: null, from_day: null, until_day: null } },
    ],
  };
  const sent = pricesOf(draftOf(prices)).prices;
  expect(sent).toEqual({ ...prices, parts: [{ ...prices.parts[0], times: { ...night, from_time: "22:00", until_time: "06:00" } }, prices.parts[1]] });
});

it.each([
  { price: "" },
  { price: "0.12345" },
  { from: "22:00" },
  { from: "22:10", until: "23:00" },
  { from: "22:00", until: "22:00" },
  { days: Array<boolean>(7).fill(false) },
  { fromDay: "4-1" },
  { fromDay: "2-30", untilDay: "3-1" },
])("says which price is wrong: %j", (wrong) => {
  const draft = draftOf();
  draft.parts = [{ ...newPart(7), price: "0.49", ...wrong }];
  expect([...pricesOf(draft).wrong]).toEqual([7]);
});

it("says what else is wrong", () => {
  const draft = { ...draftOf(), tax: "101", free: "1.5", parts: [] };
  expect([...pricesOf(draft).wrong]).toEqual(["tax", "free"]);
});

it("says when a price counts", () => {
  expect(describeTimes("en", night)).toBe("22:00–06:00 · Sat, Sun · 1 Apr – 30 Sept");
  expect(describeTimes("de", { weekdays: [0] })).toBe("Mo");
  expect(describeTimes("en", {})).toBe("");
});

it("finds the version that counts", () => {
  const versions = ["2027-03-01", "2027-02-01", "2027-01-01"].map((day) => ({ valid_from: `${day}T00:00:00Z` }));
  expect(countsAt(versions, Date.parse("2027-02-10"))).toBe(versions[1]);
  expect(countsAt(versions, Date.parse("2026-02-10"))).toBeUndefined();
});
