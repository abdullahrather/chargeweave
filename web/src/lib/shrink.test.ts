import { expect, it } from "vitest";
import { fitted } from "./shrink";

it("makes photos smaller, and never larger", () => {
  expect(fitted(4000, 3000)).toEqual({ width: 2000, height: 1500 });
  expect(fitted(3000, 6000)).toEqual({ width: 1000, height: 2000 });
  expect(fitted(640, 480)).toEqual({ width: 640, height: 480 });
  expect(fitted(9000, 1)).toEqual({ width: 2000, height: 1 });
});
