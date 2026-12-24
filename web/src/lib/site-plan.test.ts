import { expect, it } from "vitest";
import { fillRows, put, sizeOf, takeOff, whoIsOn } from "./site-plan";

const plan = { a: { column: 0, row: 0 }, b: { column: 2, row: 1 } };

it("puts a station on a free square", () => {
  expect(put(plan, "a", { column: 1, row: 0 })).toEqual({ ...plan, a: { column: 1, row: 0 } });
  expect(put(plan, "c", { column: 1, row: 0 })).toEqual({ ...plan, c: { column: 1, row: 0 } });
});

it("lets two stations change places, but takes nobody's place away", () => {
  expect(put(plan, "a", plan.b)).toEqual({ a: plan.b, b: plan.a });
  expect(put(plan, "c", plan.b)).toBe(plan);
});

it.each([
  { column: -1, row: 0 },
  { column: 0, row: 40 },
])("stays on the plan: %j", (spot) => {
  expect(put(plan, "a", spot)).toBe(plan);
});

it("takes a station off", () => {
  expect(takeOff(plan, "a")).toEqual({ b: plan.b });
});

it("fills free squares row by row", () => {
  const filled = fillRows(plan, ["c", "d", "e", "f"], 3);
  expect(["c", "d", "e", "f"].map((id) => [filled[id].column, filled[id].row])).toEqual([[1, 0], [2, 0], [0, 1], [1, 1]]);
});

it("doesn't leave the plan when it is full", () => {
  const ids = Array.from({ length: 41 }, (_, number) => `s${number}`);
  expect(Object.keys(fillRows({}, ids, 1))).toHaveLength(40);
});

it("is as large as it has to be", () => {
  expect(sizeOf(plan)).toEqual({ columns: 3, rows: 2 });
  expect(sizeOf(plan, 2, { columns: 6, rows: 2 })).toEqual({ columns: 6, rows: 4 });
  expect(sizeOf({}, 2)).toEqual({ columns: 1, rows: 1 });
  expect(sizeOf({ a: { column: 39, row: 0 } }, 2).columns).toBe(40);
  expect(whoIsOn(plan, { column: 2, row: 1 })).toBe("b");
});
