import { expect, test, type Page } from "@playwright/test";
import { Charger } from "./charger";
import { call, linkFromMail, newAddress, newPerson } from "./people";

async function newOrganisation(page: Page, baseURL: string) {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL }]);
  return { token, id };
}

/** A field by its label. Next.js keeps the page before in the document, hidden. */
const field = (page: Page, label: string) => page.getByLabel(label, { exact: true }).filter({ visible: true });
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });

/** For what shows up by itself: the pages look every five seconds. */
const live = { timeout: 15_000 };

test("from the first site to a charging car", async ({ page, baseURL }) => {
  const { id } = await newOrganisation(page, baseURL!);
  await page.goto(`/en/organisations/${id}`);
  await page.getByRole("link", { name: "Add a site" }).click();
  await field(page, "Name of the site").fill("Hafenparkhaus");
  await button(page, "Add the site").click();
  await expect(page.getByText("Please fill this in.")).toBeVisible();
  await field(page, "Address").fill("Kaistraße 4, 24103 Kiel");
  await button(page, "Add the site").click();
  await expect(page.getByRole("heading", { name: "Hafenparkhaus" })).toBeVisible();

  await page.getByRole("link", { name: "Add a station: Hafenparkhaus" }).click();
  await field(page, "Name of the station").fill("Deck 1, left");
  await field(page, "Identity").fill("CW 1");
  await button(page, "Add the station").click();
  await expect(page.getByText("This doesn't look right.")).toBeVisible();
  await field(page, "Identity").fill("CW-1");
  await button(page, "Add the station").click();
  await expect(page.getByRole("heading", { name: "Deck 1, left is ready to connect" })).toBeVisible();
  const [address, identity, password] = await page.locator("code").filter({ visible: true }).allTextContents();
  expect(address).toMatch(new RegExp(`/ocpp/${id}$`));
  await page.getByRole("link", { name: "Go to the station" }).click();
  await expect(page.getByText("Never connected")).toBeVisible();
  await expect(page.getByText(password)).toHaveCount(0);

  // From here on, the page follows the charger by itself.
  const charger = await Charger.connect(id, identity, password);
  await charger.status(1, "Available");
  await charger.status(2, "Faulted", "GroundFailure");
  await expect(page.getByText("Voltavia")).toBeVisible(live);
  await expect(page.getByText("The station reports: GroundFailure")).toBeVisible();
  // Only the free point can start.
  await expect(button(page, "Start charging")).toHaveCount(1);

  let transaction = 0;
  charger.answer = (action, payload) => {
    if (action === "RemoteStartTransaction" && payload.connectorId === 1) {
      setTimeout(async () => (transaction = await charger.charge(1, { wattHours: 4250, watts: 10_800, soc: 62 })));
    }
    return { status: "Accepted" };
  };
  await button(page, "Start charging").click();
  await expect(page.getByText("The station agreed.")).toBeVisible();
  await expect(page.getByRole("img", { name: "Battery at 62%" })).toBeVisible(live);
  await expect(page.getByText("10.8 kW").first()).toBeVisible();

  charger.answer = () => ({ status: "Rejected" });
  await button(page, "Stop charging").click();
  await expect(page.getByText("The station refused.")).toBeVisible();
  charger.answer = (action, payload) => {
    if (action === "RemoteStopTransaction" && payload.transactionId === transaction) {
      setTimeout(async () => {
        await charger.stop(transaction, 5000);
        await charger.status(1, "Available");
      });
    }
    return { status: "Accepted" };
  };
  await button(page, "Stop charging").click();
  await expect(button(page, "Start charging")).toBeVisible(live);

  const asked: unknown[] = [];
  charger.answer = (action, payload) => {
    asked.push([action, payload]);
    return { status: "Accepted" };
  };
  await button(page, "Restart").click();
  await page.getByRole("checkbox", { name: "Restart at once" }).check();
  await page.getByRole("dialog").getByRole("button", { name: "Restart" }).click();
  await expect.poll(() => asked).toEqual([["Reset", { type: "Hard" }]]);

  await page.getByRole("link", { name: "Charging sessions" }).click();
  await expect(page.getByRole("row", { name: /Deck 1, left/ })).toContainText("5.00 kWh");
  await page.getByRole("row", { name: /Deck 1, left/ }).getByRole("link", { name: /\d{2}:\d{2}/ }).click();
  await expect(page.getByRole("heading", { name: "Charging session" })).toBeVisible();
  await expect(page.getByText("Stopped from the website")).toBeVisible();
  const curve = page.getByRole("slider", { name: "Energy in kWh" });
  await curve.focus();
  await expect(curve).toHaveAttribute("aria-valuetext", /^5\.00.kWh after 0.min$/);
  await page.keyboard.press("ArrowLeft");
  await expect(curve).toHaveAttribute("aria-valuetext", /^4\.25.kWh/);

  await page.getByRole("link", { name: "Messages about this session" }).click();
  await expect(page.getByRole("heading", { name: "Messages about this session" })).toBeVisible();
  const said = page.getByRole("listitem").filter({ has: page.locator("details") });
  await expect(said.first()).toContainText("StopTransaction");
  await said.first().click();
  await expect(said.first().getByRole("region", { name: "Message" })).toContainText('"meterStop": 6000');
  await field(page, "Kind of message").fill("starttransaction");
  await button(page, "Filter").click();
  await expect(said).toHaveCount(1);
  await page.goto(`/en/organisations/${id}/sessions`);

  await page.getByRole("link", { name: "Deck 1, left" }).click();
  await button(page, "New password").click();
  await page.getByRole("dialog").getByRole("button", { name: "New password" }).click();
  await expect(page.getByText("The new password, shown only now:")).toBeVisible();
  await button(page, "Remove").click();
  await page.getByRole("dialog").getByRole("button", { name: "Remove" }).click();
  await expect(page.getByText("No stations here yet.")).toBeVisible();
  await page.getByRole("link", { name: "Edit site: Hafenparkhaus" }).click();
  await button(page, "Delete the site").click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete the site" }).click();
  await expect(page.getByRole("heading", { name: "No sites yet" })).toBeVisible();
  charger.close();
});

test("a viewer looks, and changes nothing", async ({ page, baseURL }) => {
  const { token, id } = await newOrganisation(page, baseURL!);
  const base = `/organisations/${id}`;
  const site = await call<{ id: string }>("POST", `${base}/sites`, { name: "Hafenparkhaus", address: "Kaistraße 4" }, token);
  const station = await call<{ id: string; password: string }>("POST", `${base}/sites/${site.id}/stations`, { name: "Deck 1", identity: "CW-1" }, token);
  const second = await newPerson("Jonas Brandt", newAddress("jonas"));
  const members = await call<{ user_id: string }[]>("GET", `${base}/members`, undefined, token);
  const me = await call<{ email: string }>("GET", "/me", undefined, second);
  await call("POST", `${base}/invitations`, { email: me.email, role: "owner" }, token);
  const link = await linkFromMail(me.email, "invitation");
  await call("POST", "/invitations/accept", { token: new URL(link, "http://web").searchParams.get("token") }, second);
  await call("PATCH", `${base}/members/${members[0].user_id}`, { role: "viewer" }, second);

  const charger = await Charger.connect(id, "CW-1", station.password);
  await charger.status(1, "Available");
  await page.goto(`/de/organisations/${id}/stations`);
  await expect(page.getByText("1 Frei", { exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Standort hinzufügen" })).toHaveCount(0);
  await page.getByRole("link", { name: "Deck 1" }).click();
  await expect(page.getByRole("heading", { name: "Ladepunkt 1" })).toBeVisible();
  await expect(button(page, "Laden starten")).toHaveCount(0);
  await expect(button(page, "Entfernen")).toHaveCount(0);
  await page.goto(`/de/organisations/${id}/sites/new`);
  await expect(page.getByRole("heading", { name: "Diese Seite gibt es nicht" })).toBeVisible();
  charger.close();
});

test("a page changes when something happens, without asking again and again", async ({ page, baseURL }) => {
  const { token, id } = await newOrganisation(page, baseURL!);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Hafenparkhaus", address: "Kiel" }, token);
  const add = (identity: string) =>
    call<{ id: string; password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: identity, identity }, token);
  const [station, other] = [await add("CW-1"), await add("CW-2")];
  const charger = await Charger.connect(id, "CW-1", station.password);
  await charger.status(1, "Available");

  const following = page.waitForResponse(/\/changes$/);
  await page.goto(`/en/organisations/${id}/stations/${station.id}`);
  expect((await following).headers()["content-type"]).toBe("text/event-stream");
  await expect(page.getByText("Free")).toBeVisible();
  // The station has just connected, and gets its list of cards.
  await page.waitForTimeout(3000);
  let reads = 0;
  page.on("request", (request) => (reads += request.headers()["rsc"] && !request.headers()["next-router-prefetch"] ? 1 : 0));
  // Longer than the page waits when it can't hear of changes.
  await page.waitForTimeout(7000);
  expect(reads).toBe(0);
  const elsewhere = await Charger.connect(id, "CW-2", other.password);
  await page.waitForTimeout(3000);
  expect(reads, "another station is none of this page's business").toBe(0);
  await charger.status(1, "Faulted", "GroundFailure");
  await expect(page.getByText("The station reports: GroundFailure")).toBeVisible({ timeout: 4000 });
  charger.close();
  elsewhere.close();
});

test("cards decide who charges", async ({ page, baseURL }) => {
  const { token, id } = await newOrganisation(page, baseURL!);
  const base = `/organisations/${id}`;
  const site = await call<{ id: string }>("POST", `${base}/sites`, { name: "Hafenparkhaus", address: "Kaistraße 4" }, token);
  const station = await call<{ password: string }>("POST", `${base}/sites/${site.id}/stations`, { name: "Deck 1", identity: "CW-1" }, token);
  const charger = await Charger.connect(id, "CW-1", station.password);
  const verdict = async () => ((await charger.call("Authorize", { idTag: "04A1B2C3" })).idTagInfo as { status: string }).status;
  expect(await verdict()).toBe("Invalid");

  // It charges once anyone may, and its number shows up.
  await page.goto(`/en/organisations/${id}/settings`);
  await page.getByRole("checkbox", { name: /Let every card charge/ }).check();
  await button(page, "Save").click();
  await expect(page.getByText("Saved.")).toBeVisible();
  expect(await verdict()).toBe("Accepted");
  await charger.charge(1);
  await page.getByRole("link", { name: "Charging sessions" }).click();
  await page.getByRole("link", { name: "Add the card 04A1B2C3" }).click();
  await expect(field(page, "Card number")).toHaveValue("04A1B2C3");
  await field(page, "Label").fill("Van 1");
  await field(page, "Valid until (optional)").fill("2099-12-31");
  await button(page, "Add the card").click();
  await expect(page.getByText("Van 1 can charge now.")).toBeVisible();
  await expect(page.getByText("Valid until 31 Dec 2099")).toBeVisible();
  await expect(field(page, "Label")).toHaveValue("");

  await button(page, "Block: Van 1").click();
  await expect(page.getByText("Blocked", { exact: true })).toBeVisible();
  expect(await verdict()).toBe("Blocked");
  await page.getByRole("link", { name: "Charging sessions" }).click();
  await expect(page.getByRole("row", { name: /Deck 1/ })).toContainText("Van 1");
  await page.getByRole("link", { name: "Cards" }).click();
  await field(page, "Search by label or number").fill("nobody");
  await button(page, "Search").click();
  await expect(page.getByText("No card matches.")).toBeVisible();
  await page.getByRole("link", { name: "Show all cards" }).click();
  await button(page, "Delete: Van 1").click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByText("There are no cards yet.")).toBeVisible();
  charger.close();
});
