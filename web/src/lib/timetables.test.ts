import { expect, it } from "vitest";
import { draftOf, timetableOf, weekdays } from "./timetables";

it("begins the week on Monday", () => {
  expect(weekdays("en", "long")[0]).toBe("Monday");
  expect(weekdays("de", "short")).toEqual(["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]);
});

it("gives back what it was made from", () => {
  const timetable = {
    leaves_at: ["06:30:00", null, null, null, null, null, null],
    percent: null,
    kwh: 25,
    exceptions: [{ day: "2026-12-24", leaves_at: null }],
  };
  const draft = draftOf(timetable);
  expect(draft).toEqual({ times: ["06:30", "", "", "", "", "", ""], need: "25", unit: "kwh", exceptions: [{ day: "2026-12-24", time: "" }] });
  expect(timetableOf(draft)).toEqual({ ...timetable, leaves_at: ["06:30", null, null, null, null, null, null] });
});

it("leaves it to the API to refuse a need that is no number", () => {
  const draft = { ...draftOf(null), need: "a lot", exceptions: [{ day: "", time: "07:00" }] };
  expect(timetableOf(draft)).toMatchObject({ percent: 0, kwh: null, exceptions: [] });
});
