import { expect, test } from "vitest";
import { readCents, writeCents } from "./cents";

test("cents with a comma or a point", () => {
  expect(["8", "8,1", " 15.25 ", "0"].map(readCents)).toEqual([8, 8.1, 15.25, 0]);
  expect(["", "-1", "1.234", "1,2,3", "ten", "1e2"].map(readCents)).toEqual(Array(6).fill(undefined));
  expect([writeCents("de", 8.1), writeCents("en", 8.1), writeCents("de", 15)]).toEqual(["8,1", "8.1", "15"]);
});
