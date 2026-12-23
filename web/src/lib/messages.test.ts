import { expect, it } from "vitest";
import { pretty } from "./messages";

it("writes JSON with a line per value and leaves other text alone", () => {
  expect(pretty('[3,"1",{"status":"Accepted"}]')).toBe('[\n  3,\n  "1",\n  {\n    "status": "Accepted"\n  }\n]');
  expect(pretty("[1.50,12345678901234567890]")).toBe("[\n  1.50,\n  12345678901234567890\n]");
  expect(pretty("not json")).toBe("not json");
});
