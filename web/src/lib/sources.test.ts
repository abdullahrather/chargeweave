import { expect, it } from "vitest";
import { sourceOf, sourcesOf } from "./sources";

const id = "0198c1f2-7a3b-7c4d-8e5f-0123456789ab";
const page = (operation: string, given: Record<string, unknown> = {}) => sourceOf({ operation, arguments: given }).page;

it("leads to the page that shows the same", () => {
  expect(page("getUsage", { first: "2026-12-01", last: "2026-12-24", site_id: id })).toBe(`analytics?first=2026-12-01&last=2026-12-24&site=${id}`);
  expect(page("listMessages", { station_id: id, limit: 50 })).toBe(`stations/${id}/messages`);
  expect(page("listAlarms", { open: false })).toBe("alarms?show=over");
  expect(page("listAlarms")).toBe("alarms");
  expect(sourceOf({ operation: "getStation", arguments: { station_id: id } }).about).toBe(id);
});

it("has no page for what isn't an ID or isn't known", () => {
  expect(page("getStation", { station_id: "../../account" })).toBeUndefined();
  expect(page("getStation", { station_id: { a: 1 } })).toBeUndefined();
  expect(page("getStation")).toBeUndefined();
  expect(page("search", { q: "Kiel" })).toBeUndefined();
  expect(page("constructor")).toBeUndefined();
});

it("names each page once", () => {
  const messages = (limit: number) => ({ operation: "listMessages", arguments: { station_id: id, limit } });
  expect(sourcesOf([messages(50), messages(100), { operation: "listStations", arguments: {} }])).toHaveLength(2);
});
