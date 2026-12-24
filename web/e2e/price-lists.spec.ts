import { expect, test } from "@playwright/test";
import { call, newAddress, newPerson } from "./people";

test("a price list with a price for the night", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  await call("POST", `/organisations/${id}/sites`, { name: "Depot Süd", address: "Kiel" }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  const main = page.getByRole("main");
  await page.goto(`/en/organisations/${id}/price-lists`);
  await main.getByRole("link", { name: "Add a price list" }).click();

  // What is missing is said when saving, not before.
  const save = main.getByRole("button", { name: "Save the prices" });
  await save.click();
  await expect(main.getByText("It needs a price with at most four decimals.")).toBeVisible();
  await main.getByLabel("Name", { exact: true }).fill("Everyone");
  await main.getByLabel("Price, price 1").fill("0,49");
  const example = main.getByRole("region", { name: "What a stop would cost" });
  await expect(example.getByText("€19.60")).toHaveCount(2);

  // The one for the night has to come first.
  await main.getByRole("button", { name: "Add a price" }).click();
  await main.getByLabel("Price, price 2").fill("0.29");
  await main.getByLabel("Only at certain times").nth(1).check();
  await main.getByLabel("From, price 2").fill("19:00");
  await main.getByLabel("Until, price 2").fill("06:00");
  await expect(example.getByText("€19.60")).toHaveCount(2);
  await main.getByRole("button", { name: "Move price 2 up" }).click();
  // An hour at each price: 20 kWh for 9.80 and 20 for 5.80.
  await expect(example.getByText("€15.60")).toBeVisible();
  await expect(example.getByText("€2.49 of that is tax")).toBeVisible();
  await save.click();

  await expect(main.getByRole("heading", { name: "Everyone", level: 1 })).toBeVisible();
  await expect(main.getByRole("listitem").filter({ hasText: "19:00–06:00" })).toContainText("€0.29 / kWh");
  await expect(main.getByText("Usual", { exact: true })).toBeVisible();

  // New prices for later, and taken back.
  await main.getByRole("link", { name: "Set new prices" }).click();
  await main.getByLabel("Price, price 2").fill("0.59");
  await main.getByLabel("They count from").fill("2099-01-01T00:00");
  await save.click();
  await expect(main.getByRole("heading", { name: /^From 1 Jan 2099/ })).toBeVisible();
  await expect(main.getByText("€0.59 / kWh")).toBeVisible();
  await main.getByRole("button", { name: "Take back" }).click();
  await expect(main.getByText("€0.59 / kWh")).toHaveCount(0);

  // A site chooses it for itself.
  await main.getByLabel("Site or station").selectOption("Depot Süd");
  await main.getByRole("button", { name: "Use it there" }).click();
  await main.getByRole("button", { name: "Don't use it at Depot Süd any more" }).click();
  await expect(main.getByRole("button", { name: /^Don't use it/ })).toHaveCount(0);

  await main.getByRole("button", { name: "Delete the price list" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete the price list" }).click();
  await expect(main.getByText("There are no price lists yet")).toBeVisible();
});
