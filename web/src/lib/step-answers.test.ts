import { expect, it } from "vitest";
import { progressOf, readAnswer } from "./step-answers";

it("reads answers as people type them", () => {
  expect(readAnswer("number", " 0,35 ")).toBe(0.35);
  expect(readAnswer("number", "-12.5")).toBe(-12.5);
  expect(readAnswer("number", "about 5")).toBeUndefined();
  expect(readAnswer("check", "false")).toBe(false);
  expect(readAnswer("check", "maybe")).toBeUndefined();
  expect(readAnswer("text", " 12 ")).toBe("12");
  expect(readAnswer("number", " ")).toBeNull();
});

it("counts no and zero as answers", () => {
  const steps = [false, 0, null, null].map((value, at) => ({ value, required: at !== 3 }));
  expect(progressOf(steps)).toEqual({ all: 4, answered: 2, wrong: 1, missing: 1 });
});
