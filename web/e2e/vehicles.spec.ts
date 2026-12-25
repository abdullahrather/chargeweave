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
  const keeps = page.getByRole("textbox", { name: "Give power back, but keep at least" });
  await keeps.fill("5");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(keeps).toHaveAttribute("aria-invalid", "true");
  await keeps.fill("40");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(main.locator("dt", { hasText: "Gives power back, but keeps" }).locator("..")).toContainText("40%");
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

test("a van leaves by its timetable", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Depot Süd", address: "Kiel" }, token);
  const added = await call<{ password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Bay 1", identity: "CW-1" }, token);
  const van = await call<{ id: string }>("POST", `/organisations/${id}/vehicles`, { name: "Van 1", site_id: site.id }, token);
  await call("POST", `/organisations/${id}/cards`, { number: "04A1B2C3", label: "Key ring", vehicle_id: van.id }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  const main = page.getByRole("main");

  await page.goto(`/en/organisations/${id}/vehicles/${van.id}`);
  await page.getByText("Add a timetable").click();
  await page.getByLabel("Monday").fill("06:30");
  await page.getByRole("button", { name: "Monday's time until Friday" }).click();
  await expect(page.getByLabel("Friday")).toHaveValue("06:30");
  await expect(page.getByLabel("Saturday")).toHaveValue("");
  await page.getByLabel("Saturday").fill("09:00");
  await page.getByLabel("Sunday").fill("09:00");
  await page.getByRole("button", { name: "Save the timetable" }).click();
  await expect(page.getByText("This doesn't look right.")).toBeVisible();
  await page.getByLabel("What it needs by then").fill("80");
  await page.getByRole("button", { name: "Save the timetable" }).click();
  await expect(page.getByText("Say first how much the battery holds")).toBeVisible();

  await page.getByLabel("Unit").selectOption("kWh");
  await page.getByLabel("What it needs by then").fill("35");
  await page.getByRole("button", { name: "Add a day" }).click();
  await page.getByLabel("Day", { exact: true }).fill("2099-12-24");
  await page.getByRole("button", { name: "Save the timetable" }).click();
  await expect(page.getByText("The timetable is saved.")).toBeVisible();
  await expect(main.getByRole("listitem").filter({ hasText: "Tue" })).toContainText("06:30");
  await expect(main.getByText("24 Dec 2099: stays")).toBeVisible();
  await expect(main.locator("dt", { hasText: "Next departure" })).toBeVisible();

  const charger = await Charger.connect(id, "CW-1", added.password);
  await charger.charge(1, { since: new Date(Date.now() - 4 * 3_600_000), wattHours: 36_000, watts: 11_000, soc: 40 });
  const [session] = await call<{ id: string }[]>("GET", `/organisations/${id}/charging-sessions`, undefined, token);
  await page.goto(`/en/organisations/${id}/sessions/${session.id}`);
  await expect(main.locator("dt", { hasText: "Leaves at" }).locator("..")).toContainText("by the timetable");
  await expect(main.locator("dt", { hasText: "Needs until then" }).locator("..")).toContainText("35 kWh");

  await page.goto(`/en/organisations/${id}/vehicles`);
  await page.getByRole("link", { name: "Departures at Depot Süd" }).click();
  await expect(page.getByRole("heading", { name: "Departures at Depot Süd" })).toBeVisible();
  const row = main.getByRole("listitem").filter({ hasText: "Van 1" });
  await expect(row).toContainText("Ready");
  charger.close();

  await page.goto(`/en/organisations/${id}/vehicles/${van.id}`);
  await page.getByText("Change the timetable").click();
  await page.getByRole("button", { name: "Delete the timetable" }).click();
  await expect(page.getByText("It has none, so it charges as usual at the site.")).toBeVisible();
});

test("a charging point is reserved for a van", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Depot Süd", address: "Kiel" }, token);
  const added = await call<{ id: string; password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Bay 1", identity: "CW-1" }, token);
  const van = await call<{ id: string }>("POST", `/organisations/${id}/vehicles`, { name: "Van 1" }, token);
  await call("POST", `/organisations/${id}/cards`, { number: "04A1B2C3", label: "Key ring", vehicle_id: van.id }, token);
  await call("POST", `/organisations/${id}/cards`, { number: "0000", label: "Lost", blocked: true }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  const charger = await Charger.connect(id, "CW-1", added.password);
  await charger.status(1, "Available");
  const main = page.getByRole("main");

  await page.goto(`/en/organisations/${id}/stations/${added.id}`);
  const reserve = async () => {
    await main.getByRole("button", { name: "Reserve", exact: true }).click();
    const dialog = page.getByRole("dialog", { name: "Reserve charging point 1" });
    await expect(dialog.getByRole("option")).toHaveText(["Key ring"]);
    await dialog.getByRole("button", { name: "Reserve" }).click();
    await expect(dialog.getByText("This doesn't look right.")).toBeVisible();
    // A minute ago, so it is tomorrow.
    const time = new Date(Date.now() - 60_000);
    await dialog.getByLabel("Until").fill([time.getHours(), time.getMinutes()].map((part) => String(part).padStart(2, "0")).join(":"));
    await dialog.getByRole("button", { name: "Reserve" }).click();
    await expect(dialog).toBeHidden();
  };

  // What the station says decides.
  charger.answer = () => ({ status: "Occupied" });
  await reserve();
  await expect(main.getByText("Refused: the charging point is in use or reserved already.")).toBeVisible();
  await expect(main.getByText("Kept for")).toHaveCount(0);

  const asked: [string, Record<string, unknown>][] = [];
  charger.answer = (action, payload) => {
    asked.push([action, payload]);
    return { status: "Accepted" };
  };
  await reserve();
  await expect(main.getByText("Kept for Van 1")).toBeVisible();
  expect(asked).toEqual([["ReserveNow", expect.objectContaining({ connectorId: 1, idTag: "04A1B2C3" })]]);
  await charger.status(1, "Reserved");
  await expect(main.getByText("Reserved", { exact: true })).toBeVisible();
  await expect(main.getByRole("button", { name: "Reserve", exact: true })).toHaveCount(0);
  await expect(main.getByRole("button", { name: "Start charging" })).toHaveCount(0);

  await page.goto(`/en/organisations/${id}/vehicles/${van.id}`);
  await main.getByRole("link", { name: "Bay 1, charging point 1" }).click();
  await main.getByRole("button", { name: "Cancel the reservation" }).click();
  await expect(main.getByText("Everyone can charge there again.")).toBeVisible();
  await expect(main.getByText("Kept for Van 1")).toHaveCount(0);
  expect(asked[1]).toEqual(["CancelReservation", { reservationId: asked[0][1].reservationId }]);
  charger.close();
});
