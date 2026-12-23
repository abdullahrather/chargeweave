import { expect, it } from "vitest";
import { sitePages } from "./site-pages";

const counts = (sites: number[]) => sitePages(sites.map((stations) => ({ stations }))).map((page) => page.map(({ stations }) => stations));

it("keeps sites whole", () => {
  expect(counts([60, 40, 1, 250, 0, 99, 1, 1])).toEqual([[60, 40], [1], [250], [0, 99, 1], [1]]);
  expect(counts([])).toEqual([]);
});

it("doesn't put hundreds of empty sites on one page", () => {
  expect(counts(Array(250).fill(0)).map((page) => page.length)).toEqual([100, 100, 50]);
});
