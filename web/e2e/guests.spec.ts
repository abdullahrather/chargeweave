import { expect, test } from "@playwright/test";
import { Charger } from "./charger";
import { call, newAddress, newPerson } from "./people";

test("a guest scans the code, pays, charges and gets a receipt", async ({ page, context, browser, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Hafen West", address: "Kai 4, Kiel" }, token);
  const added = await call<{ id: string; password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Einfahrt", identity: "CW-1" }, token);
  const parts = [{ kind: "start", price: 0.35 }, { kind: "energy", price: 0.5 }];
  await call("POST", `/organisations/${id}/price-lists`, { name: "Everyone", prices: { currency: "EUR", tax_percent: 19, parts } }, token);
  const charger = await Charger.connect(id, "CW-1", added.password);
  const asked = new Map<string, Record<string, unknown>>();
  charger.answer = (action, payload) => {
    asked.set(action, payload);
    return { status: "Accepted" };
  };
  await charger.status(1, "Available");

  // The operator lets guests pay, and looks at the codes to print.
  const operator = await browser.newContext({ baseURL });
  await operator.addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  const office = await operator.newPage();
  await office.goto(`/en/organisations/${id}/sites/${site.id}`);
  await office.getByLabel("Amount to reserve").fill("5");
  await office.getByRole("button", { name: "Save" }).last().click();
  await expect(office.getByText("This is not valid.").or(office.locator("[aria-invalid=true]")).first()).toBeVisible();
  await office.getByLabel("Amount to reserve").fill("50");
  await office.getByRole("button", { name: "Save" }).last().click();
  await expect(office.getByRole("status").filter({ hasText: /saved/i })).toBeVisible();
  await office.goto(`/en/organisations/${id}/stations/${added.id}`);
  await office.getByRole("link", { name: "QR codes for guests" }).click();
  await expect(office.getByRole("img", { name: "QR code of charging point 1" })).toBeVisible();
  const address = await office.getByRole("link", { name: /\/charge\// }).getAttribute("href");

  // The guest has no account and changes their mind once at Stripe.
  await page.goto(`/en${new URL(address!).pathname}`);
  await expect(page.getByRole("heading", { name: "Hafen West" })).toBeVisible();
  await expect(page.getByText("€0.50 / kWh")).toBeVisible();
  const pay = page.getByRole("button", { name: "Reserve €50.00 and charge" });
  await pay.click();
  await page.getByRole("link", { name: "Back" }).click();
  await pay.click();
  await page.getByRole("button", { name: "Pay with a card that works" }).click();
  await expect(page.getByRole("heading", { name: "Plug in now" })).toBeVisible({ timeout: 15_000 });

  await expect.poll(() => asked.get("RemoteStartTransaction"), { timeout: 10_000 }).toBeTruthy();
  const { idTag } = asked.get("RemoteStartTransaction")!;
  const { transactionId } = await charger.call("StartTransaction", { connectorId: 1, idTag, meterStart: 1000, timestamp: new Date().toISOString() });
  await charger.status(1, "Charging");
  await charger.measure(1, transactionId as number, { wattHours: 4_000, watts: 11_000, soc: 40 });
  await expect(page.getByRole("heading", { name: "Your car is charging" })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText("€2.35")).toBeVisible({ timeout: 15_000 });

  // Someone else sees that it is taken.
  const other = await context.newPage();
  await other.goto(`/en${new URL(address!).pathname}`);
  await expect(other.getByText("In use", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Stop charging" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Stop charging" }).click();
  await expect.poll(() => asked.get("RemoteStopTransaction"), { timeout: 10_000 }).toEqual({ transactionId });
  await charger.stop(transactionId as number, 5_000);
  await charger.status(1, "Available");
  await expect(page.getByRole("heading", { name: "Thank you and have a good trip" })).toBeVisible({ timeout: 20_000 });
  const receipt = page.getByRole("region", { name: "Receipt" });
  await expect(receipt.getByText("Paid by card")).toBeVisible();
  await expect(receipt.getByText("€2.85")).toHaveCount(2);
  await expect(page.getByText("€47.15 of what was reserved have been released.")).toBeVisible();

  await office.goto(`/en/organisations/${id}/revenue/payments`);
  await expect(office.getByRole("main").getByRole("listitem").filter({ hasText: "€2.85" })).toContainText("Paid");
  await office.goto(`/en/organisations/${id}/revenue/ledger`);
  await expect(office.getByRole("row", { name: /Paid by card: charged/ })).toContainText("-€2.85");
  charger.close();
  await operator.close();
});
