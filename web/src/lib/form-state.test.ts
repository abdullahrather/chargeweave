import { describe, expect, it } from "vitest";
import { getDictionary } from "@/i18n/dictionaries";
import { failed, readLimit, safeNext } from "./form-state";

describe("safeNext", () => {
  it.each([
    ["/de/invitation?token=abc", "/de/invitation?token=abc"],
    ["/en/organisations", "/en/organisations"],
    ["//evil.example/en/x", null],
    ["/\\evil.example/en/x", null],
    ["https://evil.example/en/x", null],
    ["/en/../../elsewhere", null],
    ["/api/x", null],
    ["", null],
  ])("%s → %s", (next, expected) => {
    expect(safeNext(next)).toBe(expected);
  });
});

describe("failed", () => {
  it("explains each refused field in the visitor's language", () => {
    const problem = { code: "invalid", message: "…", fields: { email: "invalid", password: "too_short" } } as const;
    expect(failed(getDictionary("de"), 422, problem, { email: "mira@" })).toEqual({
      fields: { email: "Das sieht nicht richtig aus.", password: "Bitte mindestens 10 Zeichen verwenden." },
      values: { email: "mira@" },
    });
  });

  it("asks to wait after too many tries", () => {
    expect(failed(getDictionary("en"), 429).error).toMatch(/wait a while/);
  });
});

it("reads limits: whole numbers, or nothing for never", () => {
  expect(["", " 15 ", "0", "1.5", "-3", "ten", "1234567"].map(readLimit)).toEqual([null, 15, 0, undefined, undefined, undefined, undefined]);
});
