import { expect, test } from "@playwright/test";
import { Charger } from "./charger";
import { call, newAddress, newPerson } from "./people";

test("a van, its card and what it charged", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Depot Süd", address: "Kiel" }, token);
  const added = await call<{ password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Bay 1", identity: "CW-1" }, token);
  await call("POST", `/organisations/${id}/vehicles`, { name: "Van 2" }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  const main = page.getByRole("main");

  await page.goto(`/en/organisations/${id}/vehicles`);
  await page.getByLabel("Name", { exact: true }).fill("Van 1");
  await page.getByLabel("Licence plate (optional)").fill("ki-nl 1");
  await page.getByLabel("Battery, in kWh (optional)").fill("big");
  await page.getByLabel("Usually charges at").selectOption("Depot Süd");
  await page.getByRole("button", { name: "Add the vehicle" }).click();
  await expect(page.getByText("This doesn't look right.")).toBeVisible();
  await page.getByLabel("Battery, in kWh (optional)").fill("75");
  await page.getByRole("button", { name: "Add the vehicle" }).click();
  await expect(page.getByText("Van 1 is there now.")).toBeVisible();
  await expect(page.getByText("KI-NL 1 · 75 kWh · Depot Süd")).toBeVisible();

  await page.getByRole("link", { name: "Van 1" }).click();
  await expect(page.getByRole("heading", { name: "Van 1", level: 1 })).toBeVisible();
  const van = page.url();
  await page.getByRole("link", { name: "Add a card for it" }).click();
  await expect(page.getByLabel("Vehicle (optional)").locator("option:checked")).toHaveText("Van 1");
  await page.getByLabel("Label", { exact: true }).fill("Key ring");
  await page.getByLabel("Card number").fill("04A1B2C3");
  await page.getByRole("button", { name: "Add the card" }).click();
  const vehicle = page.getByLabel("Vehicle of the card Key ring");
  await expect(vehicle.locator("option:checked")).toHaveText("Van 1");

  // It shows up while it charges, without loading the page again.
  await page.goto(van);
  await expect(main.getByText("Not charging")).toBeVisible();
  const charger = await Charger.connect(id, "CW-1", added.password);
  const first = await charger.charge(1, { watts: 11_000, soc: 40 });
  await expect(main.getByText("Charging at Bay 1")).toBeVisible();
  await expect(page.getByRole("img", { name: "Battery at 40%" })).toBeVisible();
  await charger.stop(first, 9_000);
  await expect(main.getByText("Not charging")).toBeVisible();

  // Blocking the card doesn't take it off the van. The next choice does.
  await page.goto(`/en/organisations/${id}/cards`);
  await page.getByRole("button", { name: "Block: Key ring" }).click();
  await expect(page.getByText("Blocked", { exact: true })).toBeVisible();
  await expect(vehicle.locator("option:checked")).toHaveText("Van 1");
  await page.getByRole("button", { name: "Unblock: Key ring" }).click();
  await expect(page.getByText("Valid", { exact: true })).toBeVisible();
  await vehicle.selectOption("Van 2");
  await page.getByRole("button", { name: "Save: Key ring" }).click();
  await expect(page.getByRole("button", { name: "Save: Key ring" })).toHaveCount(0);

  // What is over stays with the van that charged.
  await charger.charge(1, { watts: 7_000 });
  await page.goto(`/en/organisations/${id}/sessions`);
  await expect(page.getByRole("row").nth(1)).toContainText("Van 2");
  await expect(page.getByRole("row").nth(2)).toContainText("Van 1");
  await page.getByRole("row").nth(2).getByRole("link").last().click();
  await expect(main.locator("dt", { hasText: "Vehicle" }).locator("..")).toContainText("Van 1");
  charger.close();

  await page.goto(van);
  await page.getByRole("button", { name: "Delete the vehicle" }).click();
  await page.getByRole("dialog", { name: "Delete Van 1?" }).getByRole("button", { name: "Delete the vehicle" }).click();
  await expect(page).toHaveURL(/vehicles$/);
  await expect(main.getByRole("link", { name: "Van 2" })).toBeVisible();
  await expect(main.getByRole("link", { name: "Van 1" })).toHaveCount(0);
});
