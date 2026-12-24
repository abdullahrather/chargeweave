import { expect, test } from "@playwright/test";
import { call, newAddress, newPerson } from "./people";

test("the circuits of a site and what hangs on them", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Hafenparkhaus", address: "Kiel" }, token);
  await call("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Deck 1", identity: "CW-1" }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  const field = (label: string) => page.getByLabel(label, { exact: true }).filter({ visible: true });
  const button = (name: string) => page.getByRole("button", { name, exact: true }).filter({ visible: true });
  const toCopy = (label: string) => page.getByText(label, { exact: true }).locator("..").locator("code");
  const main = page.getByRole("main");

  await page.goto(`/en/organisations/${id}/stations`);
  await page.getByRole("link", { name: "Circuits: Hafenparkhaus" }).click();
  await expect(page.getByRole("heading", { name: "Circuits of Hafenparkhaus" })).toBeVisible();
  await field("Name of the circuit").fill("Main");
  await field("Limit in amps").fill("lots");
  await button("Add a circuit").click();
  await expect(page.getByText("This doesn't look right.")).toBeVisible();
  await field("Limit in amps").fill("250");
  await button("Add a circuit").click();
  await expect(page.getByText("250 A per phase")).toBeVisible();

  await field("Name of the circuit").fill("Row A");
  await field("Limit in amps").fill("63");
  await field("Fed by").selectOption({ label: "Main" });
  await button("Add a circuit").click();
  await expect(main.getByRole("heading", { level: 2 })).toHaveText(["Main", "Row A", "Not on a circuit", "Add a circuit", "Wait for cheap electricity"]);

  await page.getByRole("link", { name: "Deck 1" }).click();
  await field("Circuit").selectOption({ label: "\u2003Row A" });
  await field("Amps per charging point").fill("lots");
  await button("Save the changes").click();
  await expect(page.getByText("This doesn't look right.")).toBeVisible();
  await field("Amps per charging point").fill("32");
  await field("Phases").selectOption({ label: "L2 L3 L1" });
  await button("Save the changes").click();
  await expect(page.getByText("The changes are saved.")).toBeVisible();
  await expect(field("Phases")).toHaveValue("L2L3L1");
  await page.getByRole("link", { name: "Circuits", exact: true }).click();
  await expect(page.getByText("32 A, L2 L3 L1")).toBeVisible();
  await expect(page.getByText("Not on a circuit")).toHaveCount(0);

  await page.getByLabel("Change: Main").click();
  await field("Limit in amps").first().fill("200");
  await button("Save the changes").click();
  await expect(page.getByText("200 A per phase")).toBeVisible();

  await field("Building at most, in amps").fill("80");
  await button("Save the building").click();
  await expect(page.getByText("Building: up to 80 A")).toBeVisible();
  await expect(page.getByText("Not measured")).toBeVisible();
  const address = await toCopy("Where the meter reports to").innerText();
  await button("New key for the meter").click();
  const key = await toCopy("The meter's key, shown only now:").innerText();
  await call("POST", address, { amps: [12.5, 0, 3] }, key);
  await page.reload();
  await expect(page.getByText("12.5\u00a0A / 0\u00a0A / 3\u00a0A")).toBeVisible();
  await expect(main.getByRole("listitem").filter({ hasText: /^L1/ }).first()).toHaveText(/^L112\.5\sA, could be up to 46\sA$/);
  await expect(main.getByText("Not connected")).toBeVisible();
  await page.getByLabel("Change: Main").click();

  await field("Battery, in kWh").fill("100");
  await button("Save the battery").click();
  await expect(page.getByText("This doesn't look right.")).toBeVisible();
  await field("Battery's power, in kW").fill("50");
  await button("Save the battery").click();
  await expect(page.getByText("Battery: 100 kWh")).toBeVisible();
  await expect(page.getByText("hasn't reported yet")).toBeVisible();
  const reports = await toCopy("Address for the controller").innerText();
  await button("New key for the battery").click();
  const batteryKey = await toCopy("Key of the battery").innerText();
  expect(await call("POST", reports, { percent: 54, watts: 12_340 }, batteryKey)).toEqual({ watts: 0, seconds: 60 });
  await page.reload();
  await expect(page.getByText(/^54% full, charging with 12\.3\skW/)).toBeVisible();
  await page.getByLabel("Change: Main").click();

  await button("Delete the circuit").click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete the circuit" }).click();
  await expect(page.getByText("Take the stations and circuits off it first.")).toBeVisible();
});
