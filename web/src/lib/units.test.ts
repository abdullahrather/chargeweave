import { expect, it } from "vitest";
import { day, dayRange, duration, energy, percent, power, powerRange, price, shortDay, spent, uptimePercent } from "./units";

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

it("writes how much of the time something was up", () => {
  expect(plain(uptimePercent("en", "99.99"))).toBe("99.99%");
  expect(plain(uptimePercent("de", "100.00"))).toBe("100,00 %");
  expect(uptimePercent("en", null)).toBe("–");
  // Never more than it was.
  expect([0, 30, 119, 93_900].map((seconds) => plain(spent(seconds)))).toEqual(["0 min", "< 1 min", "1 min", "26 h 5 min"]);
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

it("days from one to another", () => {
  expect(dayRange("en", "2027-01-08", "2027-01-08")).toBe("8 January 2027");
  expect(dayRange("en", "2027-01-04", "2027-01-10").replace(/\s/g, " ")).toMatch(/^4 ?– ?10 January 2027$/);
  expect(shortDay("en", "2027-01-08")).toBe("8 Jan");
});
