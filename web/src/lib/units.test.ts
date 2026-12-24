import { expect, it } from "vitest";
import { day, duration, energy, percent, power, powerRange, price } from "./units";

const plain = (text: string) => text.replaceAll("\u00a0", " ");

it("writes numbers the way each language does", () => {
  expect(plain(energy("en", 12345))).toBe("12.35 kWh");
  expect(plain(energy("de", 1234567))).toBe("1.234,57 kWh");
  expect(plain(power("de", 11040))).toBe("11,0 kW");
  expect(plain(powerRange("en", 4140, 7360))).toBe("4.1–7.4 kW");
  expect(plain(powerRange("en", 11040, 11040))).toBe("11.0 kW");
  expect(plain(percent("en", 62.4))).toBe("62%");
  expect(plain(percent("de", 62.4))).toBe("62 %");
  expect(plain(price("en", 81.25))).toBe("8.13 ct/kWh");
  expect(plain(price("de", -5.5))).toBe("-0,55 ct/kWh");
});

it("writes how long something took", () => {
  expect(plain(duration("2027-01-01T10:00:00Z", "2027-01-01T11:05:20Z"))).toBe("1 h 5 min");
  expect(plain(duration("2027-01-01T10:00:00Z", "2027-01-01T10:59:40Z"))).toBe("1 h 0 min");
  // A charger's clock may be wrong.
  expect(plain(duration("2027-01-01T10:00:00Z", "2027-01-01T09:00:00Z"))).toBe("0 min");
});

it("writes a day", () => {
  expect(day("en", "2027-01-01T23:59:59Z")).toBe("1 Jan 2027");
  expect(day("de", "2027-01-01T23:59:59Z")).toBe("01.01.2027");
});
