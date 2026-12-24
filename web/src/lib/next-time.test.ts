import { expect, it } from "vitest";
import { nextTime, timeHere } from "./next-time";

it("finds the next time a clock shows it", () => {
  const now = new Date(2026, 11, 31, 18, 30, 20);
  expect(nextTime("19:00", now)).toEqual(new Date(2026, 11, 31, 19, 0));
  expect(nextTime("18:30", now)).toEqual(new Date(2027, 0, 1, 18, 30));
  expect(nextTime("07:05", now)).toEqual(new Date(2027, 0, 1, 7, 5));
  for (const wrong of ["", "24:00", "7:30", "12:60", "null"]) expect(nextTime(wrong, now)).toBeNull();
  expect(timeHere(new Date(2027, 0, 1, 7, 5))).toBe("07:05");
});
