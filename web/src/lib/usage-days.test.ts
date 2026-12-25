import { expect, test } from "vitest";
import { change, chosenPeriod, daysIn, endsOf, sitesOf, ticksOf } from "./usage-days";

const today = "2027-03-31";
const nothing = { first: "", last: "", step: "" };

test("without a wish it is the last 30 days, with today", () => {
  const period = chosenPeriod(nothing, today);
  expect(period).toEqual({ first: "2027-03-02", last: today, step: "day" });
  expect(daysIn(period)).toBe(30);
});

test("the period asked for, but none that can't be", () => {
  const asked = (first: string, last: string, step = "") => chosenPeriod({ first, last, step }, today);
  expect(asked("2027-01-01", "2027-02-28")).toEqual({ first: "2027-01-01", last: "2027-02-28", step: "week" });
  expect(asked("2027-01-01", "2099-01-01").last).toBe(today);
  expect(asked("2027-02-30", "2027-03-10").first).toBe("2027-02-09");
  expect(asked("2027-03-20", "2027-03-10").first).toBe("2027-02-09");
  expect(asked("2027-13-01", "nonsense", "hour")).toEqual({ first: "2027-03-02", last: today, step: "day" });
  const longest = asked("2020-01-01", "2027-03-31");
  expect([daysIn(longest), longest.step]).toEqual([366, "month"]);
  expect(asked("2027-01-01", "2027-03-31", "day").step).toBe("day");
});

test("each part ends where the next one begins", () => {
  expect(endsOf(["2027-01-06", "2027-01-11", "2027-01-18"], "2027-01-20")).toEqual(["2027-01-10", "2027-01-17", "2027-01-20"]);
});

test("only a few bars have a name below", () => {
  const named = (count: number, step: "day" | "month") => ticksOf(count, step).flatMap((named, i) => (named ? [i] : []));
  expect(named(30, "day")).toEqual([0, 8, 16, 24]);
  expect(named(7, "day")).toEqual([0, 2, 4, 6]);
  expect(named(1, "day")).toEqual([0]);
  expect(named(13, "month")).toHaveLength(13);
});

test("the change since the time before", () => {
  expect([change("en", 112, 100), change("en", 50, 100), change("en", 100, 100), change("en", 5, 0)]).toEqual(["+12%", "-50%", "0%", undefined]);
});

test("a site with revenue or uptime is in the table without a session too", () => {
  const usage = { sessions: 2, energy_wh: 9000, returned_wh: 0, connected_seconds: 60 };
  const up = { up_seconds: 1, down_seconds: 0, maintenance_seconds: 0 };
  const found = sitesOf({
    sites: [{ ...usage, site_id: "a", site: "Depot" }],
    revenue: [
      { currency: "CHF", total: 100, tax: 0, before: { total: 0, tax: 0 }, periods: [], sites: [{ site_id: "a", site: "Depot", total: 100, tax: 0 }] },
      { currency: "EUR", total: 357, tax: 57, before: { total: 0, tax: 0 }, periods: [], sites: [{ site_id: "a", site: "Depot", total: 119, tax: 19 }, { site_id: "b", site: "Harbour", total: 238, tax: 38 }] },
    ],
    uptime: { ...up, percent: "99.00", before: null, points: 2, sites: [{ ...up, percent: "99.00", points: 2, site_id: "c", site: "Market" }] },
  });
  expect(found.map(({ name, usage, earned, uptime }) => [name, usage.sessions, earned, uptime])).toEqual([
    ["Depot", 2, [{ currency: "CHF", net: 100 }, { currency: "EUR", net: 100 }], null],
    ["Harbour", 0, [{ currency: "EUR", net: 200 }], null],
    ["Market", 0, [], "99.00"],
  ]);
  expect(sitesOf({ sites: [], revenue: null, uptime: { ...up, percent: null, before: null, points: 0, sites: [] } })).toEqual([]);
});
