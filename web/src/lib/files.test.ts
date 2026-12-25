import { expect, test, vi } from "vitest";
import { isTooLarge } from "./files";

vi.mock("server-only", () => ({}));

test.each([
  ["100", false],
  ["101", true],
  ["1e9", true],
  ["what", true],
  [undefined, true],
])("a request that says it has %s bytes, of 100", (said, tooLarge) => {
  const request = new Request("http://website.invalid", { method: "POST", headers: said ? { "Content-Length": said } : {} });
  expect(isTooLarge(request, 100)).toBe(tooLarge);
});
