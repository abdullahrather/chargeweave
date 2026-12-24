import { expect, test } from "vitest";
import type { Downtime } from "./api/client";
import { around, beginOf, chosenMonth, piecesOf } from "./uptime-strip";

test("months begin by the clock in Germany", () => {
  expect(new Date(beginOf("2027-01")).toISOString()).toBe("2026-12-31T23:00:00.000Z");
  // The clocks change on the last Sunday of March and October.
  expect(["2027-03", "2027-04", "2027-10", "2027-11"].map((month) => new Date(beginOf(month)).getUTCHours())).toEqual([23, 22, 22, 23]);
});

test("the months around one", () => {
  expect(around("2027-01")).toEqual({ before: "2026-12", after: "2027-02" });
  expect(around("2026-12")).toEqual({ before: "2026-11", after: "2027-01" });
});

test("a month that isn't one, or hasn't begun, is this one", () => {
  expect(["2026-11", "2027-02", "2026-13", ""].map((asked) => chosenMonth(asked, "2027-01-08"))).toEqual(["2026-11", "2027-01", "2027-01", "2027-01"]);
});

const down = (state: Downtime["state"], evse: number | null, began_at: string, ended_at: string | null): Downtime => ({ state, evse, connector: evse, error: null, began_at, ended_at });

test("a strip shows what concerns its charging point, within the month and up to now", () => {
  // April has 30 days, so a day and a half is a twentieth of it.
  const point = { month: "2027-04", evse: 1, since: "2027-04-03T22:00:00Z", now: Date.parse("2027-04-15T22:00:00Z") };
  const pieces = piecesOf(point, [
    down("offline", null, "2027-04-14T10:00:00Z", null),
    down("faulted", 1, "2027-03-01T10:00:00Z", "2027-04-06T22:00:00Z"),
    down("faulted", 2, "2027-04-08T10:00:00Z", "2027-04-09T10:00:00Z"),
    down("unavailable", 1, "2027-04-01T10:00:00Z", "2027-04-02T10:00:00Z"),
  ]);
  expect(pieces.map(({ kind, left, width }) => [kind, Math.round(left * 100) / 100, Math.round(width * 100) / 100])).toEqual([
    ["up", 10, 40],
    ["faulted", 10, 10],
    ["offline", 45, 5],
  ]);
});
