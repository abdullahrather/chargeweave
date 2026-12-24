import { randomInt } from "node:crypto";
import { expect, test } from "@playwright/test";
import { Charger } from "./charger";
import { emptyMap } from "./map";
import { call, invoiceDetails, newAddress, newPerson } from "./people";

test("a driver finds a site on the map, with its prices and free points", async ({ page, context, browser, baseURL }) => {
  // Somewhere on the Atlantic, so that sites of other tests aren't in view.
  const position = { latitude: 30 + randomInt(1e6) / 1e5, longitude: -40 + randomInt(1e6) / 1e5 };
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Hafen West", address: "Kai 4, Kiel", position }, token);
  const added = await call<{ id: string; password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Einfahrt", identity: "CW-1" }, token);
  const prices = { currency: "EUR", tax_percent: 19, parts: [{ kind: "energy", price: 0.5 }] };
  await call("POST", `/organisations/${id}/price-lists`, { name: "Everyone", prices }, token);
  await call("PUT", `/organisations/${id}/invoice-details`, invoiceDetails, token);
  await call("PUT", `/organisations/${id}/sites/${site.id}/guests`, { reserve: 50 }, token);
  const charger = await Charger.connect(id, "CW-1", added.password);
  await charger.status(1, "Available");
  await charger.status(2, "Preparing");

  // The operator says what the station has.
  const operator = await browser.newContext({ baseURL });
  await operator.addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  const office = await operator.newPage();
  await office.goto(`/de/organisations/${id}/stations/${added.id}`);
  const outlet = office.locator("form").filter({ has: office.getByLabel("Stecker") });
  await outlet.getByLabel("Stecker").selectOption("CCS");
  await outlet.getByRole("button", { name: "Stecker und Leistung speichern" }).click();
  await expect(outlet.locator("[aria-invalid=true]")).toHaveCount(1);
  await outlet.getByLabel("Leistung jedes Ladepunkts, in kW").fill("62,5");
  await outlet.getByRole("button", { name: "Stecker und Leistung speichern" }).click();
  await expect(outlet.getByText("Gespeichert")).toBeVisible();
  await expect(outlet.getByLabel("Leistung jedes Ladepunkts, in kW")).toHaveValue("62,5");
  await operator.close();

  // The driver has no account.
  await emptyMap(context);
  await page.goto("/en");
  await page.getByRole("link", { name: "Find a charging point" }).click();
  await expect(page.getByRole("heading", { name: "Find a charging point" })).toBeVisible();
  await context.grantPermissions(["geolocation"]);
  await context.setGeolocation(position);
  await page.getByRole("button", { name: "Near me" }).click();
  const found = page.getByRole("link", { name: /^Hafen West.*Kai 4, Kiel.*1 of 2 free.*CCS · up to 62.5 kW/ });
  await expect(found).toBeVisible();
  await page.getByLabel("Power").selectOption("150 kW or more");
  await expect(found).toBeHidden();
  await expect(page.getByText("Nothing here fits.")).toBeVisible();
  await page.getByLabel("Power").selectOption("50 kW or more");
  await page.getByLabel("Plug").selectOption("CCS");
  await page.getByRole("button", { name: "Hafen West" }).click();
  await page.getByRole("region", { name: "Hafen West" }).getByRole("link", { name: "Prices and charging points: Hafen West" }).click();

  await expect(page.getByRole("heading", { name: "Hafen West", level: 1 })).toBeVisible();
  await expect(page.getByText("€0.50 / kWh")).toBeVisible();
  await expect(page.getByText("€50.00 are reserved on your card.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Charging point 2 In use" })).toBeVisible();
  // Back on the map, it shows the same place.
  await page.getByRole("link", { name: "Map", exact: true }).click();
  await expect(found).toBeVisible();
  await found.click();
  await page.getByRole("link", { name: "Charging point 1 Free" }).click();
  await expect(page.getByRole("button", { name: "Reserve €50.00 and charge" })).toBeVisible();
  charger.close();
});
