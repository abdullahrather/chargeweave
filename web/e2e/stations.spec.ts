import { expect, test, type Page } from "@playwright/test";
import { Charger } from "./charger";
import { emptyMap } from "./map";
import { call, linkFromMail, newAddress, newPerson } from "./people";

async function newOrganisation(page: Page, baseURL: string) {
  await emptyMap(page.context());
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
  test.slow(); // goes through many pages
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

test("a page doesn't miss what happens before it hears of changes", async ({ page, baseURL }) => {
  const { token, id } = await newOrganisation(page, baseURL!);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Hafenparkhaus", address: "Kiel" }, token);
  const station = await call<{ id: string; password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Deck 1", identity: "CW-1" }, token);
  let connect = () => {};
  const connected = new Promise<void>((resolve) => (connect = resolve));
  await page.route(/\/changes$/, async (route) => {
    await connected;
    await route.continue();
  });
  await page.goto(`/en/organisations/${id}/stations/${station.id}`);
  await expect(page.getByText("Never connected")).toBeVisible();
  const charger = await Charger.connect(id, "CW-1", station.password);
  await charger.status(1, "Faulted", "GroundFailure");
  // By now it was announced, and only then the page listens.
  await page.waitForTimeout(1500);
  connect();
  await expect(page.getByText("The station reports: GroundFailure")).toBeVisible({ timeout: 10_000 });
  charger.close();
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
  await page.locator("form").filter({ hasText: "Let every card charge" }).getByRole("button", { name: "Save" }).click();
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

test("sites on the map", async ({ page, baseURL }) => {
  const { token, id } = await newOrganisation(page, baseURL!);
  const base = `/organisations/${id}`;
  const add = (name: string, latitude: number, longitude: number) =>
    call<{ id: string }>("POST", `${base}/sites`, { name, address: "Kiel", position: { latitude, longitude } }, token);
  const harbour = await add("Hafenparkhaus", 54.3165, 10.1365);
  await add("Betriebshof Nord", 54.327, 10.178);
  await add("Marienplatz", 48.1374, 11.5755);

  // A position is typed or chosen on the map.
  await page.goto(`/en${base}/sites/new`);
  await field(page, "Name of the site").fill("Yard");
  await field(page, "Address").fill("Preetz");
  const position = field(page, "Position on the map");
  await position.fill("somewhere");
  await button(page, "Add the site").click();
  await expect(page.getByText("Please enter latitude and longitude")).toBeVisible();
  const map = page.getByRole("region", { name: "Map" }).filter({ visible: true });
  await map.click({ position: { x: 120, y: 90 } });
  await expect(position).toHaveValue(/^\d+\.\d{5}, -?\d+\.\d{5}$/);
  await position.fill("54,2350; 10,2820");
  await button(page, "Add the site").click();
  await page.getByRole("link", { name: "Edit site: Yard" }).click();
  await expect(position).toHaveValue("54.23500, 10.28200");
  await position.fill("");
  await button(page, "Save the changes").click();
  await expect(page.getByText("The changes are saved.")).toBeVisible();

  await page.goto(`/en${base}/stations`);
  await page.getByRole("link", { name: "Map", exact: true }).click();
  await expect(page.getByRole("link", { name: "Put Yard on the map" })).toBeVisible();
  const marker = (name: string) => page.locator(".maplibregl-marker").getByRole("button", { name, exact: true });
  // The two in Kiel are one from far away, and apart from near.
  await expect(marker("Marienplatz")).toBeVisible();
  await marker("2 sites").click();
  await marker("Hafenparkhaus").click();
  const chosen = page.getByRole("region", { name: "Hafenparkhaus" });
  await expect(chosen.getByText("No stations here yet.")).toBeVisible();

  // What happens there shows up by itself, and leaves the map where it is.
  const { password } = await call<{ password: string }>("POST", `${base}/sites/${harbour.id}/stations`, { name: "Deck 1", identity: "CW-1" }, token);
  const charger = await Charger.connect(id, "CW-1", password);
  await charger.status(1, "Available");
  await expect(chosen.getByText("1 Free")).toBeVisible(live);
  await expect(marker("Betriebshof Nord")).toBeVisible();

  // The list does the same without a mouse.
  await page.getByRole("button", { name: /^Marienplatz/, pressed: false }).press("Enter");
  await expect(page.getByRole("region", { name: "Marienplatz" })).toBeVisible();
  await expect(marker("Marienplatz")).toBeInViewport();
  await page.getByRole("button", { name: /^Hafenparkhaus/, pressed: false }).press("Enter");
  await chosen.getByRole("link", { name: "Show the stations: Hafenparkhaus" }).click();
  await expect(page.getByRole("link", { name: "Deck 1" })).toBeInViewport();
  charger.close();
});

test("the map's sites stay when its background doesn't load", async ({ page, baseURL }) => {
  const { token, id } = await newOrganisation(page, baseURL!);
  await page.context().route("https://tiles.openfreemap.org/**", (route) => route.abort());
  const position = { latitude: 54.3165, longitude: 10.1365 };
  await call("POST", `/organisations/${id}/sites`, { name: "Hafenparkhaus", address: "Kiel", position }, token);
  await page.goto(`/en/organisations/${id}/stations/map`);
  await expect(page.getByText("The map's background can't be loaded right now.")).toBeVisible();
  await page.locator(".maplibregl-marker").getByRole("button", { name: "Hafenparkhaus" }).click();
  await expect(page.getByRole("region", { name: "Hafenparkhaus" })).toBeVisible();
});

test("a fault becomes an alarm, somebody takes it, and it closes by itself", async ({ page, baseURL }) => {
  // The server looks for alarms every 15 seconds.
  test.setTimeout(90_000);
  const soon = { timeout: 25_000 };
  const { token, id } = await newOrganisation(page, baseURL!);
  const base = `/organisations/${id}`;
  const site = await call<{ id: string }>("POST", `${base}/sites`, { name: "Hafenparkhaus", address: "Kaistraße 4" }, token);
  const { password } = await call<{ password: string }>("POST", `${base}/sites/${site.id}/stations`, { name: "Deck 1", identity: "CW-1" }, token);

  await page.goto(`/en${base}/settings`);
  const faulty = field(page, "Faulty for this many minutes");
  await expect(faulty).toHaveValue("2");
  await faulty.fill("soon");
  const save = page.locator("form").filter({ has: faulty }).getByRole("button", { name: "Save the rules" });
  await save.click();
  await expect(page.getByText("This doesn't look right.")).toBeVisible();
  await faulty.fill("0");
  await field(page, "Send emails if nobody takes an alarm for this many minutes").fill("0");
  await save.click();
  await expect(page.getByText("Saved.")).toBeVisible();

  await page.getByRole("link", { name: "Alarms", exact: true }).click();
  await expect(page.getByRole("heading", { name: "No alarms" })).toBeVisible();
  const charger = await Charger.connect(id, "CW-1", password);
  await charger.status(1, "Faulted", "GroundFailure");
  await expect(page.getByText("The station reports: GroundFailure")).toBeVisible(soon);
  await expect(page.getByRole("link", { name: "Alarms 1 nobody has taken" })).toBeVisible();
  const { email } = await call<{ email: string }>("GET", "/me", undefined, token);
  expect(await linkFromMail(email, "alarms")).toContain(`/en${base}/alarms`);

  await button(page, "I'll take care of it: Deck 1").click();
  await expect(page.getByText("Mira Kowalski takes care of it")).toBeVisible();
  await expect(page.getByRole("link", { name: "Alarms", exact: true })).toBeVisible();
  await button(page, "Turn my emails off").click();
  await expect(page.getByText("You get no emails about alarms.")).toBeVisible();

  await charger.status(1, "Available");
  await expect(page.getByRole("heading", { name: "No alarms" })).toBeVisible(soon);
  await page.getByRole("link", { name: "Over", exact: true }).click();
  await expect(page.getByText("Over since")).toBeVisible();
  charger.close();
});

test("one command for several stations", async ({ page, baseURL }) => {
  const { token, id } = await newOrganisation(page, baseURL!);
  const base = `/organisations/${id}`;
  const chargers: Record<string, Charger> = {};
  const asked: string[] = [];
  for (const [site, names] of Object.entries({ Hafenparkhaus: ["Deck 1", "Deck 2", "Deck 3"], Betriebshof: ["Van 1"] })) {
    const added = await call<{ id: string }>("POST", `${base}/sites`, { name: site, address: "Kiel" }, token);
    for (const name of names) {
      const identity = name.replace(" ", "-");
      const { password } = await call<{ password: string }>("POST", `${base}/sites/${added.id}/stations`, { name, identity }, token);
      if (name === "Deck 3") continue; // never connects
      const charger = (chargers[name] = await Charger.connect(id, identity, password));
      await charger.status(1, "Available");
      charger.answer = (action) => {
        if (action === "Reset") asked.push(name);
        return { status: name === "Deck 2" ? "Rejected" : "Accepted" };
      };
    }
  }

  await page.goto(`/en${base}/stations`);
  await page.getByRole("link", { name: "Several at once" }).click();
  await expect(button(page, "Restart")).toBeDisabled();
  await page.getByRole("checkbox", { name: "Hafenparkhaus" }).check();
  await expect(page.getByText("3 chosen")).toBeVisible();
  // What is chosen stays chosen while one looks for more.
  await page.getByRole("searchbox").fill("betriebs van");
  await expect(page.getByRole("checkbox", { name: "Hafenparkhaus" })).toHaveCount(0);
  await page.getByRole("checkbox", { name: "All 1 shown" }).check();
  await expect(page.getByText("4 chosen")).toBeVisible();
  await page.getByRole("checkbox", { name: "Van 1" }).uncheck();
  await button(page, "Restart").click();
  const dialog = page.getByRole("dialog", { name: "Restart 3 stations?" });
  await dialog.getByRole("button", { name: "Restart" }).click();

  await expect(page.getByRole("heading", { name: "Restart", exact: true })).toBeVisible();
  await expect(page.getByText("3 of 3 done")).toBeVisible(live);
  const row = (name: string) => page.getByRole("listitem").filter({ has: page.getByRole("link", { name, exact: true }) });
  await expect(row("Deck 1")).toContainText("Agreed");
  await expect(row("Deck 2")).toContainText("Refused");
  await expect(row("Deck 3")).toContainText("Not connected");
  await page.getByRole("link", { name: "1 Refused" }).click();
  await expect(row("Deck 1")).toHaveCount(0);
  await expect(row("Deck 2")).toBeVisible();
  expect(asked.sort()).toEqual(["Deck 1", "Deck 2"]);
  await page.getByRole("link", { name: "Several at once" }).click();
  await expect(page.getByText("3 of 3 done")).toBeVisible();
  Object.values(chargers).forEach((charger) => charger.close());
});

test("many stations are shown a few sites at a time", async ({ page, baseURL }) => {
  const { token, id } = await newOrganisation(page, baseURL!);
  const sites: string[] = [];
  for (const name of ["Site 2", "Site 10"]) {
    const site = (await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name, address: "Kiel" }, token)).id;
    sites.push(site);
    const add = (_: unknown, n: number) =>
      call("POST", `/organisations/${id}/sites/${site}/stations`, { name: `Bay ${n}`, identity: `S${sites.length}-${n}` }, token);
    await Promise.all(Array.from({ length: 51 }, add));
  }
  const heading = (name: string) => page.getByRole("heading", { name, exact: true });

  await page.goto(`/en/organisations/${id}/stations`);
  await expect(heading("Site 2")).toBeVisible();
  await expect(heading("Site 10")).toHaveCount(0);
  // The numbers are those of all sites.
  await expect(page.getByRole("definition").filter({ hasText: "102" })).toBeVisible();
  await page.getByRole("link", { name: "Next sites" }).click();
  await expect(page.getByText("Sites 2 to 2 of 2")).toBeVisible();
  await expect(heading("Site 10")).toBeInViewport();
  await expect(page.getByRole("link", { name: "Next sites" })).toHaveCount(0);
  await page.getByRole("link", { name: "Previous sites" }).click();
  await expect(heading("Site 2")).toBeInViewport();

  // The search knows the page a site is on.
  await page.keyboard.press("Control+k");
  await page.getByRole("dialog").getByRole("combobox").fill("site 10");
  await page.getByRole("option", { name: "Site 10 Kiel" }).click();
  await expect(heading("Site 10")).toBeInViewport();
});

test("what a car gives back is shown apart from what it got", async ({ page, baseURL }) => {
  const { token, id } = await newOrganisation(page, baseURL!);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Hafenparkhaus", address: "Kiel" }, token);
  const station = await call<{ id: string; password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Deck 1", identity: "CW-1" }, token);
  await call("POST", `/organisations/${id}/cards`, { number: "04A1B2C3", label: "Van 7" }, token);
  const charger = await Charger.connect(id, "CW-1", station.password);
  const hoursAgo = (hours: number) => new Date(Date.now() - hours * 3_600_000);
  const session = await charger.charge(1, { since: hoursAgo(2), wattHours: 8250, watts: 0, soc: 66 });
  await charger.measure(1, session, { at: hoursAgo(1), wattHours: 8250, watts: 11_000, soc: 74, returned: { wattHours: 500, watts: 0 } });
  await charger.measure(1, session, { wattHours: 8250, watts: 0, soc: 65, returned: { wattHours: 5700, watts: 7000 } });
  const [{ id: shown }] = await call<{ id: string }[]>("GET", `/organisations/${id}/charging-sessions`, undefined, token);

  await page.goto(`/en/organisations/${id}/sessions/${shown}`);
  const fact = (label: string) => page.locator("dt", { hasText: new RegExp(`^${label}$`) }).locator("xpath=following-sibling::dd");
  await expect(fact("Energy")).toHaveText("8.25 kWh");
  await expect(fact("Given back")).toHaveText("5.20 kWh");
  await expect(fact("Gives back")).toHaveText("7.0 kW");
  await expect(page.getByText("Gives power back", { exact: true })).toBeVisible();
  await expect(page.getByRole("figure", { name: "Given back in kWh" })).toBeVisible();
  charger.close();
});
