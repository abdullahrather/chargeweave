import { expect, it } from "vitest";
import { lastMonths, sumsOf } from "./revenue";

const row = { currency: "EUR" as const, month: "2027-01", site_id: "a", site: "Harbour", sessions: 2, total: 1190, tax: 190 };

it("adds up what each site earned in each month, without the tax", () => {
  const [krone, euro] = sumsOf([
    row,
    { ...row, month: "2027-03", sessions: -1, total: -119, tax: -19 },
    { ...row, site_id: "b", site: "Depot", sessions: 5, total: 2380, tax: 380 },
    { ...row, currency: "DKK" },
  ]);
  expect(krone).toMatchObject({ currency: "DKK", net: 1000, sessions: 2 });
  expect(euro).toMatchObject({ currency: "EUR", net: 2900, tax: 551, sessions: 6 });
  expect(euro.months.slice(0, 4)).toEqual([3000, 0, -100, 0]);
  expect(euro.sites.map(({ name, net }) => [name, net])).toEqual([["Depot", 2000], ["Harbour", 900]]);
});

it("counts months back over the turn of the year", () => {
  expect(lastMonths("2027-02-08", 4)).toEqual(["2027-02", "2027-01", "2026-12", "2026-11"]);
});
