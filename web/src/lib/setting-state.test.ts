import { expect, test } from "vitest";
import { commonSettings, settingState } from "./setting-state";

const right = { known: true, same: true, asked_at: null, answer: null };
const different = { ...right, same: false };
const asked = { ...different, asked_at: "2026-12-24T18:00:00Z" };

test.each([
  [{ known: null, same: null, asked_at: null, answer: null }, "unread"],
  [{ known: false, same: null, asked_at: null, answer: null }, "missing"],
  [{ ...right, same: null }, "untold"],
  [right, "right"],
  [different, "different"],
  [asked, "asked"],
  [{ ...asked, answer: "Accepted" }, "still"],
  [{ ...asked, answer: "Rejected" }, "refused"],
  // It says the new value already, but works with the old one.
  [{ ...asked, same: true, answer: "RebootRequired" }, "restart"],
] as const)("%o is %s", (setting, want) => {
  expect(settingState(setting, true)).toBe(want);
});

test("a station that is away gets it later", () => {
  expect(settingState(asked, false)).toBe("later");
});

test("suggests what stations of these versions have", () => {
  expect(commonSettings(["1.6"])).toContain("HeartbeatInterval");
  expect(commonSettings(["1.6", "2.0.1"])).toContain("OCPPCommCtrlr.HeartbeatInterval");
  expect(commonSettings(["2.0.1", "2.1"])).toEqual(commonSettings(["2.1"]));
  expect(commonSettings(["3.0"])).toEqual([]);
});
