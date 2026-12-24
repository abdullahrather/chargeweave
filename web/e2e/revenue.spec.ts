import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import { Charger } from "./charger";
import { call, newAddress, newPerson } from "./people";

test("what a session costs, from the plug to the ledger", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Depot Süd", address: "Kiel" }, token);
  const added = await call<{ password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Einfahrt", identity: "CW-1" }, token);
  const parts = [{ kind: "start", price: 0.35 }, { kind: "energy", price: 0.5 }];
  await call("POST", `/organisations/${id}/price-lists`, { name: "Everyone", prices: { currency: "EUR", tax_percent: 19, parts } }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  const main = page.getByRole("main");

  // While the car charges, the page says what it costs so far.
  const charger = await Charger.connect(id, "CW-1", added.password);
  const transaction = await charger.charge(1, { wattHours: 4_000, watts: 11_000 });
  await page.goto(`/en/organisations/${id}/sessions`);
  await main.getByRole("row", { name: /Einfahrt/ }).getByRole("link", { name: /20\d\d/ }).click();
  const cost = main.getByRole("region", { name: "Cost" });
  await expect(cost.getByText("So far")).toBeVisible();
  await expect(cost.getByText("€2.35")).toBeVisible();

  // The end brings the result, without loading the page again.
  await charger.stop(transaction, 9_000);
  await expect(cost.getByText("€4.85")).toBeVisible({ timeout: 15_000 });
  await expect(cost.getByText("€0.77 of that is tax")).toBeVisible();
  await expect(cost.getByText("9 kWh × €0.50")).toBeVisible();
  await expect(cost.getByText("So far")).toHaveCount(0);

  // The station corrects its report.
  await expect.poll(async () => (await call<unknown[]>("GET", `/organisations/${id}/ledger`, undefined, token)).length).toBe(1);
  await charger.stop(transaction, 10_000);
  await expect.poll(async () => (await call<unknown[]>("GET", `/organisations/${id}/ledger`, undefined, token)).length).toBe(3);
  charger.close();
  await page.reload();
  await expect(cost.getByText("€5.35")).toBeVisible();
  await cost.getByText("Earlier results: 1").click();
  await expect(cost.getByText("€4.85")).toBeVisible();

  await page.getByRole("link", { name: "Revenue" }).click();
  await expect(main.getByRole("row", { name: /Depot Süd/ })).toContainText("€4.50");
  const chart = main.getByRole("slider", { name: "Without tax, by month" });
  await chart.focus();
  await expect(chart).toHaveAttribute("aria-valuetext", /: €4\.50$/);

  // The site belongs to a hotel, which gets a share.
  await main.getByRole("link", { name: "Statements for site owners" }).click();
  await expect(main.getByText("There are no statements yet.")).toBeVisible();
  await page.goto(`/en/organisations/${id}/sites/${site.id}`);
  const agreement = main.locator("section").filter({ has: page.getByRole("heading", { name: "Owner of the site" }) }).last();
  await agreement.getByLabel("Name").fill("Hotel Seeblick");
  await agreement.getByLabel("Address").fill("Strandweg 1\n24103 Kiel");
  const save = agreement.getByRole("button", { name: "Save the agreement" });
  await save.click();
  await expect(agreement.locator("[aria-invalid=true]")).toHaveCount(1);
  await agreement.getByLabel("Share of the revenue in percent").fill("40");
  await agreement.getByLabel("Amount per kWh").fill("0,02");
  await save.click();
  // 40 % of 4.50 and two cents for each of 10 kWh.
  await expect(agreement.getByText("€2.00", { exact: true })).toBeVisible();
  await agreement.getByRole("button", { name: "Remove" }).click();
  await agreement.getByRole("dialog").getByRole("button", { name: "Remove" }).click();
  await expect(agreement.getByText("So far this month")).toHaveCount(0);

  await page.goto(`/en/organisations/${id}/revenue`);
  await main.getByRole("link", { name: "All bookings" }).click();
  await expect(main.getByRole("row")).toHaveCount(4);
  await expect(main.getByRole("row", { name: /Taken back: charged/ })).toContainText("-€4.85");
  await main.getByLabel("Site or station").fill("nowhere");
  await main.getByRole("button", { name: "Show" }).click();
  await expect(main.getByText("There are no such bookings.")).toBeVisible();

  // The month as a file.
  await main.getByLabel("Site or station").fill("");
  await main.getByLabel("Booked in").selectOption({ index: 1 });
  await main.getByRole("button", { name: "Show" }).click();
  const [download] = await Promise.all([page.waitForEvent("download"), main.getByRole("link", { name: /as CSV/ }).click()]);
  expect(download.suggestedFilename()).toMatch(/^ledger-20\d\d-\d\d\.csv$/);
  const [journal] = await Promise.all([page.waitForEvent("download"), main.getByRole("link", { name: "For accounting" }).click()]);
  expect(journal.suggestedFilename()).toMatch(/^journal-20\d\d-\d\d\.csv$/);
  const lines = (await readFile(await download.path(), "utf8")).trim().split(/\r?\n/);
  expect(lines).toHaveLength(4);
  expect(lines[1]).toContain(",Depot Süd,Einfahrt,EUR,4.85,4.08,0.77,");
});
