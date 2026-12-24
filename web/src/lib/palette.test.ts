import { expect, it } from "vitest";
import { entryOf, hasWords, neighbour, type Entry } from "./palette";

it.each([
  ["Deck 2 Harbour · NL-1", "harb 2", true],
  ["Deck 2 Harbour · NL-1", "harb 3", false],
  ["Ladevorgänge", "VORGÄNGE", true],
  ["Stations", " stat ", true],
  ["Stations", "", true],
])("looks in %j for %j", (text, query, found) => {
  expect(hasWords(text, query)).toBe(found);
});

it("knows where things are shown", () => {
  const hit = { id: "7", name: "Van", about: "04A1&B 2" };
  expect((["station", "site", "vehicle", "card"] as const).map((kind) => entryOf("/en/organisations/1", { ...hit, kind }).href)).toEqual([
    "/en/organisations/1/stations/7",
    "/en/organisations/1/stations?site=7#site-7",
    "/en/organisations/1/vehicles/7",
    "/en/organisations/1/cards?search=04A1%26B+2",
  ]);
});

it("goes round", () => {
  const entries = ["a", "b", "c"].map((name): Entry => ({ kind: "page", href: name, name }));
  const [a, b, c] = entries;
  expect(neighbour(entries, a, 1)).toBe(b);
  expect(neighbour(entries, c, 1)).toBe(a);
  expect(neighbour(entries, a, -1)).toBe(c);
  expect(neighbour([], undefined, 1)).toBeUndefined();
});
