import { expect, it } from "vitest";
import { pastDays, wholeNumber } from "./past-days";

it("counts days as they are in Germany", () => {
  // There the 9th has already begun.
  expect(pastDays(new Date("2027-01-08T23:30:00Z"), 2)).toEqual(["2027-01-08", "2027-01-07"]);
  expect(pastDays(new Date("2027-03-01T10:00:00Z"), 1)).toEqual(["2027-02-28"]);
});

it("reads numbers from addresses", () => {
  expect(wholeNumber("63", 6, 100)).toBe(63);
  expect([wholeNumber("5", 6, 100), wholeNumber("6.5", 6, 100), wholeNumber("", 0, 1), wholeNumber(["7"], 6, 9), wholeNumber(undefined, 0, 1)]).toEqual(Array(5).fill(undefined));
});
