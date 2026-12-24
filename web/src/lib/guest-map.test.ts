import { expect, it } from "vitest";
import type { GuestSite, GuestStation } from "./api/client";
import { fits, samePrices, sectionOf } from "./guest-map";

const site: GuestSite = { id: "1", name: "Hafen", address: "Kiel", position: { latitude: 54, longitude: 10 }, points: 4, free: 2, kilowatts: 150, plugs: ["ccs", "type_2"] };

it.each([
  [{ plug: "", kilowatts: 0 }, true],
  [{ plug: "ccs", kilowatts: 150 }, true],
  [{ plug: "chademo", kilowatts: 0 }, false],
  [{ plug: "", kilowatts: 151 }, false],
] as const)("looks for %j", (wanted, found) => {
  expect(fits(site, wanted)).toBe(found);
});

it("shows sites that say nothing about their power only to those who don't ask", () => {
  const silent = { ...site, kilowatts: null, plugs: [] };
  expect(fits(silent, { plug: "", kilowatts: 0 })).toBe(true);
  expect(fits(silent, { plug: "", kilowatts: 11 })).toBe(false);
});

it("brings the edges of the map back to the globe", () => {
  expect(sectionOf({ south: 50, west: 8, north: 54, east: 11 })).toEqual({ south: 50, west: 8, north: 54, east: 11 });
  expect(sectionOf({ south: -10, west: 170, north: 10, east: 200 })).toEqual({ south: -10, west: 170, north: 10, east: -160 });
  expect(sectionOf({ south: -95, west: -250, north: 95, east: 300 })).toEqual({ south: -90, west: -180, north: 90, east: 180 });
});

it("knows whether prices have to be said only once", () => {
  const prices = { currency: "EUR", tax_percent: "19", idle_free_minutes: 0, parts: [] };
  const station = (prices: unknown) => ({ code: "a", name: "A", kilowatts: null, plug: null, points: [], prices }) as unknown as GuestStation;
  expect(samePrices([station(prices), station({ ...prices })])).toBe(true);
  expect(samePrices([station(prices), station(null)])).toBe(false);
  expect(samePrices([])).toBe(true);
});
