import { expect, test } from "@playwright/test";
import { Charger } from "./charger";
import { call, newAddress, newPerson } from "./people";

const HOUR = 3_600_000;

test("what a past day would have cost", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Bürohaus", address: "Kiel" }, token);
  const added = await call<{ id: string; password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Deck 1", identity: "CW-1" }, token);
  const circuit = await call<{ id: string }>("POST", `/organisations/${id}/sites/${site.id}/circuits`, { name: "Main", amps: 63 }, token);
  await call("PUT", `/organisations/${id}/stations/${added.id}/wiring`, { wiring: { circuit_id: circuit.id, amps: 16, phases: "L1L2L3" } }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);

  // A car that the station reports a day late.
  const came = new Date(Date.now() - 30 * HOUR);
  const day = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Berlin", dateStyle: "short" }).format(came);
  const charger = await Charger.connect(id, "CW-1", added.password);
  const { transactionId } = await charger.call("StartTransaction", { connectorId: 1, idTag: "04A1B2C3", meterStart: 1000, timestamp: came.toISOString() });
  const transaction = transactionId as number;
  await charger.measure(1, transaction, { at: came, wattHours: 0, watts: 11_000 });
  await charger.measure(1, transaction, { at: new Date(came.getTime() + 2 * HOUR), wattHours: 22_000, watts: 0 });
  await charger.stop(transaction, 22_000, new Date(came.getTime() + 8 * HOUR));

  await page.goto(`/en/organisations/${id}/sites/${site.id}/circuits`);
  await page.getByRole("link", { name: "What would a past day have cost?" }).click();
  await expect(page.getByRole("heading", { name: "What if?" })).toBeVisible();
  await page.getByLabel("Day").selectOption(day);
  await page.getByRole("spinbutton", { name: "Battery, in kWh" }).fill("20");
  await page.getByRole("button", { name: "Work it out" }).click();
  await expect(page).toHaveURL(/kwh=20/);
  await expect(page.getByRole("spinbutton", { name: "Battery, in kWh" })).toHaveValue("20");
  // Prices come from the internet, so there may be none.
  const unknown = page.getByText("The prices of this day aren't known.");
  await expect(unknown.or(page.getByRole("heading", { name: /one car$/ }))).toBeVisible();
  if (!(await unknown.isVisible())) {
    await expect(page.getByRole("heading", { level: 3 })).toHaveText(["As it was", "All at once", "Planned"]);
    await expect(page.getByText("They got 22.00 kWh.")).toHaveCount(3);
  }
  charger.close();
});
