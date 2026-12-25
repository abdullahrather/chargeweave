import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import { Charger } from "./charger";
import { call, newAddress, newPerson } from "./people";

test("how much the stations are used", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  const main = page.getByRole("main");
  await page.goto(`/en/organisations/${id}/stations`);
  await page.getByRole("link", { name: "Analytics" }).click();
  await expect(main.getByText("No session began in this period.")).toBeVisible();

  const parts = [{ kind: "energy", price: 0.5 }];
  await call("POST", `/organisations/${id}/price-lists`, { name: "Everyone", prices: { currency: "EUR", tax_percent: 25, parts } }, token);
  const sites: string[] = [];
  for (const [i, name] of ["Depot Süd", "Hafen"].entries()) {
    const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name, address: "Kiel" }, token);
    const added = await call<{ password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: `Säule ${i + 1}`, identity: `CW-${i}` }, token);
    const charger = await Charger.connect(id, `CW-${i}`, added.password);
    await charger.stop(await charger.charge(1), 9_000 + i * 3_000);
    charger.close();
    sites.push(site.id);
  }
  const total = async () => (await call<{ total: { energy_wh: number } }>("GET", `/organisations/${id}/usage?first=${day(-1)}&last=${day(0)}`, undefined, token)).total.energy_wh;
  await expect.poll(total).toBe(21_000);
  await expect.poll(async () => (await call<unknown[]>("GET", `/organisations/${id}/ledger`, undefined, token)).length).toBe(2);

  await page.reload();
  const energy = main.getByRole("slider", { name: "Energy charged" });
  const amounts = main.locator("dl");
  await expect(amounts).toContainText("21.00 kWh");
  await expect(energy).toHaveAttribute("aria-valuemax", "29");
  await energy.focus();
  await expect(energy).toHaveAttribute("aria-valuetext", /20\d\d: 21\.00\skWh$/);
  await energy.press("ArrowLeft");
  await expect(energy).toHaveAttribute("aria-valuetext", /: 0\.00\skWh$/);
  // 21 kWh for 10.50, with 2.10 of tax in it.
  await expect(amounts).toContainText("€8.40");
  await expect(main.getByRole("slider", { name: "Revenue without tax" })).toHaveAttribute("aria-valuetext", /: €8\.40$/);
  await expect(main.getByRole("region", { name: "By site" }).getByRole("row").nth(1)).toHaveText(/^Hafen12\.00\skWh1.*€4\.80/);

  // The busiest hour is there without pointing at it, and the arrow keys go on from it.
  const hours = main.getByRole("slider", { name: "Cars at the same time" });
  const busiest = await hours.getAttribute("aria-valuetext");
  expect(busiest).toMatch(/day, \d\d:00–\d\d:00: /);
  await hours.focus();
  await hours.press((await hours.getAttribute("aria-valuenow")) === "0" ? "ArrowRight" : "ArrowLeft");
  await expect(hours).not.toHaveAttribute("aria-valuetext", busiest!);

  // One site, by week, and the period stays when another one is chosen.
  await main.getByRole("link", { name: "Depot Süd", exact: true }).click();
  await expect(main.getByRole("combobox", { name: "Site" })).toHaveValue(sites[0]);
  await main.getByLabel("In steps of").selectOption("Weeks");
  await main.getByRole("button", { name: "Show" }).click();
  await expect(amounts).toContainText("9.00 kWh");
  await expect(main.getByRole("region", { name: "By site" })).toHaveCount(0);
  await main.getByRole("link", { name: "Last 7 days" }).click();
  await expect(energy).toHaveAttribute("aria-valuemax", "6");
  await expect(main.getByRole("combobox", { name: "Site" })).toHaveValue(sites[0]);

  // The site is new, so nothing can be said about the days to come.
  await main.getByRole("link", { name: "What will this site need in the next days?" }).click();
  await expect(main.getByRole("heading", { name: "Forecast for Depot Süd" })).toBeVisible();
  await expect(main.getByText("needs 4 whole weeks")).toBeVisible();
  // The tab has the same name.
  await main.getByRole("link", { name: "Analytics" }).last().click();

  await main.getByRole("link", { name: "What if more cars came?" }).click();
  await main.getByLabel("More cars, in percent").fill("100");
  await main.getByRole("button", { name: "Work it out" }).click();
  await expect(page).toHaveURL(/growth=100/);
  await expect(main.getByText("This needs 7 whole days")).toBeVisible();
  await main.getByRole("link", { name: "Analytics" }).last().click();

  const [download] = await Promise.all([page.waitForEvent("download"), main.getByRole("link", { name: /as CSV/ }).click()]);
  expect(download.suggestedFilename()).toMatch(/^usage-.*\.csv$/);
  const lines = (await readFile(await download.path(), "utf8")).trim().split(/\r?\n/);
  expect(lines).toHaveLength(2);
  expect(lines[1]).toContain(",Depot Süd,1,9000.000,0.000,");
});

function day(later: number): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Berlin", dateStyle: "short" }).format(Date.now() + later * 86_400_000);
}
