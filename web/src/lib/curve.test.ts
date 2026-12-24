import { expect, it } from "vitest";
import { nearest, stepsBetween, timeSteps, valueSteps } from "./curve";

it("puts round values on the axis", () => {
  expect(valueSteps(10.8)).toEqual([0, 5, 10, 15]);
  expect(valueSteps(11)).toEqual([0, 5, 10, 15]);
  expect(valueSteps(100)).toEqual([0, 25, 50, 75, 100]);
  expect(valueSteps(0.3)).toEqual([0, 0.1, 0.2, 0.3]);
  expect(valueSteps(150)).toEqual([0, 50, 100, 150]);
  expect(valueSteps(0).length).toBeGreaterThan(1);
});

it("goes below 0 for prices that do", () => {
  expect(stepsBetween(3, 11)).toEqual([0, 5, 10, 15]);
  expect(stepsBetween(-1.2, 12)).toEqual([-5, 0, 5, 10, 15]);
  expect(stepsBetween(-50, -10)).toEqual([-60, -40, -20, 0]);
  expect(stepsBetween(0, 0).length).toBeGreaterThan(1);
});

it("puts round times on the axis", () => {
  const minutes = (length: number) => timeSteps(length * 60_000).map((at) => at / 60_000);
  expect(minutes(83)).toEqual([0, 30, 60]);
  expect(minutes(0.5)).toEqual([0]);
  expect(minutes(600)).toEqual([0, 240, 480]);
  for (const days of [1, 5, 9, 40]) expect(timeSteps(days * 86_400_000).length).toBeLessThanOrEqual(5);
});

it("finds the closest reading", () => {
  expect(nearest([0, 10, 50], 29)).toBe(1);
  expect(nearest([0, 10, 50], 31)).toBe(2);
  expect(nearest([0], 99)).toBe(0);
});
