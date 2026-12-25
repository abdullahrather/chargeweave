import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { Charger } from "./charger";
import { call, linkFromMail, newAddress, newPerson } from "./people";

test("a technician sees the stations and the work, and nothing about money", async ({ page, baseURL }) => {
  test.slow(); // goes through many pages
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const email = newAddress("tilda");
  const tilda = await newPerson("Tilda Brandt", email);
  await call("POST", `/organisations/${id}/invitations`, { email, role: "technician" }, token);
  const invitation = new URL(await linkFromMail(email, "invitation"), "http://web").searchParams.get("token");
  await call("POST", "/invitations/accept", { token: invitation }, tilda);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Harbour", address: "Kiel" }, token);
  await call("POST", `/organisations/${id}/sites/${site.id}/circuits`, { name: "Main", amps: 63 }, token);
  const station = await call<{ id: string; password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Quay 1", identity: "CW-1" }, token);
  const van = await call<{ id: string }>("POST", `/organisations/${id}/vehicles`, { name: "Van 1" }, token);
  const prices = { currency: "EUR", tax_percent: 19, parts: [{ kind: "energy", price: 0.49 }] };
  const list = await call<{ id: string }>("POST", `/organisations/${id}/price-lists`, { name: "Usual", prices }, token);
  await call("PUT", `/organisations/${id}/usual-price-list`, { price_list_id: list.id }, token);
  await call("POST", `/organisations/${id}/cards`, { number: "04A1B2C3", label: "Van key", vehicle_id: van.id }, token);
  const charger = await Charger.connect(id, "CW-1", station.password);
  const session = await charger.charge(1, { watts: 11_000, soc: 40 });
  const me = (await call<{ id: string }>("GET", "/me", undefined, tilda)).id;
  await call("POST", `/organisations/${id}/tickets`, { title: "Tighten the cable holder", station_id: station.id, assigned_to: me }, token);

  await page.context().addCookies([{ name: "chargeweave_session", value: tilda, url: baseURL! }]);
  // The email leads to the ticket.
  await page.goto(await linkFromMail(email, "tickets/[^\\s?]+"));
  await expect(page.getByRole("heading", { name: "Tighten the cable holder" })).toBeVisible();
  const tabs = page.getByRole("navigation", { name: "Organisation" }).getByRole("link");
  await expect(tabs).toHaveText(["Stations", "Alarms", "Tickets", "Charging sessions", "Analytics", "Members"]);
  await page.getByLabel("State").selectOption("In progress");
  await page.getByRole("button", { name: "Add to the ticket" }).click();
  await expect(page.getByText("State: Open → In progress")).toBeVisible();

  await page.getByRole("link", { name: "Quay 1, Harbour" }).click();
  await expect(page.getByRole("button", { name: "Restart" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Messages", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Manage" })).toHaveCount(0);

  await charger.stop(session, 9_000);
  await expect(async () => {
    const [{ cost }] = await call<{ cost: unknown }[]>("GET", `/organisations/${id}/charging-sessions`, undefined, token);
    expect(cost).toBeTruthy();
  }).toPass();
  const { id: over } = (await call<{ id: string }[]>("GET", `/organisations/${id}/charging-sessions`, undefined, tilda))[0];
  // Every page they can reach by a link works, and leads nowhere closed.
  const base = `/en/organisations/${id}`;
  const open = ["stations", "stations/map", `stations/${station.id}`, `stations/${station.id}/messages`, `sites/${site.id}/plan`, `sites/${site.id}/circuits`, "alarms", "tickets", "sessions", `sessions/${over}`, "members"];
  const leadsTo = new Set<string>();
  for (const path of open) {
    const answer = await page.goto(`${base}/${path}`);
    expect(answer!.status(), path).toBe(200);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByRole("status", { name: "Loading" })).toHaveCount(0);
    await expect(page.getByRole("main")).not.toContainText("€");
    await expect(page.getByRole("main")).not.toContainText("Van 1");
    await expect(page.getByRole("main")).not.toContainText("Van key");
    await expect(page.getByRole("main")).not.toContainText("04A1B2C3");
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    for (const link of await page.getByRole("main").getByRole("link").all()) leadsTo.add(new URL((await link.getAttribute("href"))!, baseURL).pathname);
  }
  for (const path of leadsTo) {
    if (path.startsWith(base)) {
      await page.goto(path);
      await expect(page.getByRole("heading", { name: "This page doesn't exist" }), path).toHaveCount(0);
    }
  }
  for (const closed of ["vehicles", "price-lists", "revenue", "cards", "stations/bulk", "stations/firmware", "stations/firmware/new", "stations/settings", "sites/new", `vehicles/${van.id}`]) {
    await page.goto(`${base}/${closed}`);
    await expect(page.getByText("This page doesn't exist"), closed).toBeVisible();
  }
  charger.close();
});
