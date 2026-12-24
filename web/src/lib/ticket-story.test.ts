import { expect, it } from "vitest";
import { getDictionary } from "@/i18n/dictionaries";
import { describeChanges, isLate } from "./ticket-story";

it("says what changed in the visitor's language", () => {
  const changes = {
    state: ["open", "in_progress"],
    assigned_to: [null, "{what}"],
    due_on: ["2027-01-08", null],
    unknown: ["a", "b"],
  };
  expect(describeChanges(getDictionary("en"), "en", changes)).toEqual(["State: Open → In progress", "Given to {what}", "No longer due on a certain day"]);
  expect(describeChanges(getDictionary("de"), "de", { due_on: [null, "2027-01-08"], assigned_to: ["Noah", null] })).toEqual([
    "Fällig am 08.01.2027",
    "Nicht mehr bei Noah",
  ]);
});

it("is late from the day after, until it is done", () => {
  expect(isLate({ due_on: "2027-01-08", state: "open" }, "2027-01-08")).toBe(false);
  expect(isLate({ due_on: "2027-01-08", state: "waiting" }, "2027-01-09")).toBe(true);
  expect(isLate({ due_on: "2027-01-08", state: "done" }, "2027-01-09")).toBe(false);
  expect(isLate({ due_on: null, state: "open" }, "2027-01-09")).toBe(false);
});
