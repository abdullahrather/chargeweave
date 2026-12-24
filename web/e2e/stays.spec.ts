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
  await charger.charge(1);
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
  charger.close();
});
