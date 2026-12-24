import { expect, test } from "vitest";
import { progressOf, readWaves, updateStatus } from "./firmware-progress";

test("waves are read the way people write them", () => {
  expect(readWaves("1, 10, 50, 100")).toEqual([1, 10, 50, 100]);
  expect(readWaves(" 5% 100% ")).toEqual([5, 100]);
  expect(readWaves("100")).toEqual([100]);
});

test("waves that don't rise to 100 aren't taken", () => {
  for (const text of ["", "0, 100", "10, 10, 100", "50, 10, 100", "10, 50", "ten, 100", "-1, 100", "1.5, 100", "1 2 3 4 5 6 7 8 9 10 100"]) {
    expect(readWaves(text), text).toBeNull();
  }
});

test("counts stations by status, in a fixed order", () => {
  const { all, done, failed, statuses } = progressOf({ failed: 2, done: 5, waiting: 3, installing: 0 });
  expect([all, done, failed]).toEqual([10, 5, 2]);
  expect(statuses).toEqual([["waiting", 3], ["done", 5], ["failed", 2]]);
});

test("only a status there is counts as one", () => {
  expect(updateStatus("failed")).toBe("failed");
  expect(updateStatus("toString")).toBeUndefined();
});
