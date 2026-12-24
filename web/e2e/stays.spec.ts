import { expect, test } from "@playwright/test";
import { Charger } from "./charger";
import { call, newAddress, newPerson } from "./people";

test("how long cars stay, and one that leaves at another time", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Bürohaus", address: "Kiel" }, token);
  const added = await call<{ password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Deck 1", identity: "CW-1" }, token);
  await call("POST", `/organisations/${id}/sites/${site.id}/circuits`, { name: "Main", amps: 63 }, token);
  const charger = await Charger.connect(id, "CW-1", added.password);
  await charger.charge(1, { watts: 11_000 });
  const [session] = await call<{ id: string }[]>("GET", `/organisations/${id}/charging-sessions`, undefined, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  const row = (name: string) => page.getByRole("main").locator("dt", { hasText: name }).locator("..");

  await page.goto(`/en/organisations/${id}/sites/${site.id}/circuits`);
  await page.getByLabel("Hours cars stay").fill("8");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("This doesn't look right.")).toBeVisible();
  await page.getByLabel("Energy a car needs, in kWh").fill("20");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("The changes are saved.")).toBeVisible();

  // Solar power is only asked for where a building is measured.
  await expect(page.getByText("Solar power")).toHaveCount(0);
  const [circuit] = await call<{ id: string }[]>("GET", `/organisations/${id}/sites/${site.id}/circuits`, undefined, token);
  await call("PUT", `/organisations/${id}/circuits/${circuit.id}/building`, { amps: 20 }, token);
  const { key } = await call<{ key: string }>("POST", `/organisations/${id}/circuits/${circuit.id}/meter-key`, undefined, token);
  await call("POST", `/organisations/${id}/circuits/${circuit.id}/measurements`, { amps: [-10, -10, -12.5] }, key);
  await page.goto(`/de/organisations/${id}/sites/${site.id}/circuits`);
  await expect(page.getByText("7,5 kW Solarstrom übrig")).toBeVisible();
  await page.getByLabel("Aufschlag auf den Börsenpreis").fill("viel");
  await page.getByRole("button", { name: "Preise speichern" }).click();
  await expect(page.getByLabel("Aufschlag auf den Börsenpreis")).toHaveAttribute("aria-invalid", "true");
  await page.getByLabel("Aufschlag auf den Börsenpreis").fill("15,25");
  await page.getByLabel("Vergütung für Solarstrom").fill("8,1");
  await page.getByRole("button", { name: "Preise speichern" }).click();
  await expect(page.getByText("Die Änderungen sind gespeichert.")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Aufschlag auf den Börsenpreis")).toHaveValue("15,25");

  await page.goto(`/en/organisations/${id}/sessions/${session.id}`);
  await expect(row("Leaves at")).toContainText("as usual here");
  await expect(row("Needs until then")).toContainText("20 kWh");
  await page.getByText("Change departure and energy").click();
  await page.getByLabel("Leaves at").fill("");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("This doesn't look right.")).toBeVisible();
  await page.getByLabel("Leaves at").fill("17:45");
  await page.getByLabel("Energy for this session, in kWh").fill("35");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(row("Leaves at")).toContainText(/17:45$/);
  await expect(row("Needs until then")).toContainText("35 kWh");
  await page.getByRole("button", { name: "As usual here" }).click();
  await expect(row("Needs until then")).toContainText("20 kWh");

  // Nobody limits a station that isn't on a circuit.
  await expect(page.getByText("Why this power?")).toHaveCount(0);
  charger.answer = (action) => (action === "GetConfiguration" ? {} : { status: "Accepted" });
  const [station] = await call<{ id: string }[]>("GET", `/organisations/${id}/stations`, undefined, token);
  await call("PUT", `/organisations/${id}/stations/${station.id}/wiring`, { wiring: { circuit_id: circuit.id, amps: 16, phases: "L1L2L3" } }, token);
  await expect(async () => {
    await page.reload();
    await expect(page.getByText("The charging station gives no more.")).toBeVisible({ timeout: 1000 });
  }).toPass({ timeout: 30_000 });
  await expect(page.getByText("Up to 11.0 kW")).toBeVisible();
  charger.close();
});
