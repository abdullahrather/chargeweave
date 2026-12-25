import { randomInt, randomUUID } from "node:crypto";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { Charger } from "./charger";
import { emptyMap } from "./map";
import { call, invoiceDetails, newAddress, newConversation, newPerson, payAsGuest } from "./people";
import { photo } from "./photo";

let token: string;
let organisation: string;
let site: string;
let station: string;
let session: string;
let paid: string;
let bulk: string;
let campaign: string;
let vehicle: string;
let ticket: string;
let checklist: string;
let part: string;
let priceList: string;
let code: string;
let guest: string;
let role: string;
let webhook: string;
let conversation: string;
let charger: Charger;

// An organisation with long names and an open invitation: what a page has to cope with.
test.beforeAll(async () => {
  token = await newPerson("Maximiliane Oppenheimer-Schwarzenberg", newAddress("maximiliane.oppenheimer-schwarzenberg"));
  const name = "Donaudampfschifffahrtsgesellschaft Ladeinfrastruktur";
  organisation = (await call<{ id: string }>("POST", "/organisations", { name }, token)).id;
  await call("POST", `/organisations/${organisation}/invitations`, { email: newAddress("lena"), role: "viewer" }, token);

  const van = { name: "Mannschaftstransportwagen Donaudampfschifffahrt 12", plate: "PA-DD 1234E", battery_kwh: 113 };
  vehicle = (await call<{ id: string }>("POST", `/organisations/${organisation}/vehicles`, van, token)).id;
  const timetable = { leaves_at: ["06:30", "06:30", "06:30", "06:30", "14:45", null, null], percent: 80, exceptions: [{ day: "2099-12-24", leaves_at: null }] };
  await call("PUT", `/organisations/${organisation}/vehicles/${vehicle}/timetable`, { timetable }, token);
  const card = { number: "04B7719A22C3D4E5F60718293A4B5C6D7E8F", label: "Lieferfahrzeug Schifffahrtsverwaltung 1" };
  await call("POST", `/organisations/${organisation}/cards`, { number: "04A1B2C3", label: "Schlüsselbund", vehicle_id: vehicle }, token);
  await call("POST", `/organisations/${organisation}/cards`, { ...card, vehicle_id: vehicle, expires_at: "2099-12-31T23:59:59Z" }, token);

  await call("POST", `/organisations/${organisation}/sites`, { name: "Schiffsanlegestelle Donaulände", address: "Passau" }, token);

  // A site with a station that has a bit of everything, and one that never connected.
  const place = { name: "Betriebshof Schifffahrtsverwaltung", address: "Westliche Uferpromenadenstraße 128a, 94032 Passau", position: { latitude: 48.5746, longitude: 13.4714 } };
  site = (await call<{ id: string }>("POST", `/organisations/${organisation}/sites`, place, token)).id;
  const stations = `/organisations/${organisation}/sites/${site}/stations`;
  const never = await call<{ id: string }>("POST", stations, { name: "Einfahrt", identity: "CW-2" }, token);
  const added = await call<{ id: string; password: string }>("POST", stations, { name: "Besucherparkplatz", identity: "CW-1" }, token);
  station = added.id;
  const parts = [
    { kind: "energy", price: 0.2913, times: { from_time: "22:00", until_time: "06:00", weekdays: [0, 1, 2, 3, 4], from_day: { month: 10, day: 1 }, until_day: { month: 3, day: 31 } } },
    { kind: "energy", price: 0.49 },
    { kind: "idle", price: 6 },
  ];
  const prices = { currency: "EUR", tax_percent: 19, idle_free_minutes: 30, parts };
  const lists = `/organisations/${organisation}/price-lists`;
  priceList = (await call<{ id: string }>("POST", lists, { name: "Schiffsanlegestellenbenutzungsgebühr", prices }, token)).id;
  await call("POST", `${lists}/${priceList}/versions`, { prices }, token);
  await call("POST", `${lists}/${priceList}/versions`, { prices, valid_from: "2099-12-31T23:00:00Z" }, token);
  await call("PUT", `/organisations/${organisation}/sites/${site}/price-list`, { price_list_id: priceList }, token);
  charger = await Charger.connect(organisation, "CW-1", added.password);
  const transaction = await charger.charge(1, { since: new Date(Date.now() - 5e6), wattHours: 14_250, watts: 10_800, soc: 62 });
  await charger.measure(1, transaction, { at: new Date(Date.now() - 4e6), wattHours: 3_100, watts: 11_000, soc: 21 });
  session = (await call<{ id: string }[]>("GET", `/organisations/${organisation}/charging-sessions`, undefined, token))[0].id;
  const command = { kind: "set_availability", available: true };
  bulk = (await call<{ id: string }>("POST", `/organisations/${organisation}/bulk-commands`, { command, station_ids: [station, never.id] }, token)).id;
  const firmware = { vendor: "Voltavia", model: "Duo 22", version: "3.0.0-schifffahrtsverwaltung", address: "https://firmware.invalid/voltavia/duo-22/3.0.0-schifffahrtsverwaltung.bin" };
  campaign = (await call<{ id: string }>("POST", `/organisations/${organisation}/firmware-campaigns`, firmware, token)).id;
  const settings = [
    { name: "HeartbeatInterval", value: "300" },
    { name: "MeterValuesSampledDataOfTheSchifffahrtsverwaltung", value: "Energy.Active.Import.Register,Power.Active.Import,Current.Import,SoC" },
  ];
  await call("PUT", `/organisations/${organisation}/station-settings`, { vendor: "Voltavia", model: "Duo 22", settings }, token);
  // Its cost is worked out twice, because the station corrects what it reported.
  const second = await charger.charge(2);
  for (const [corrections, wattHours] of [7_300, 7_900].entries()) {
    await charger.stop(second, wattHours);
    await expect.poll(async () => (await call<unknown[]>("GET", `/organisations/${organisation}/ledger`, undefined, token)).length).toBe(1 + 2 * corrections);
  }
  paid = (await call<{ session_id: string }[]>("GET", `/organisations/${organisation}/ledger`, undefined, token))[0].session_id;
  await charger.status(2, "Faulted", "GroundFailure");
  await charger.status(3, "Unavailable");
  const maintenance = { site_id: site, ends_at: new Date(Date.now() + 36e5).toISOString(), reason: "Isolationsüberwachungseinrichtungen austauschen" };
  await call("POST", `/organisations/${organisation}/maintenance`, maintenance, token);
  const work = { title: "Isolationsüberwachungseinrichtung austauschen", description: "Der zweite Ladepunkt meldet einen Erdschluss.", priority: "urgent", due_on: "2020-01-01", station_id: station };
  const steps = [
    { text: "Isolationsüberwachungseinrichtung ausgelöst und zurückgesetzt" },
    { text: "Schleifenimpedanz", answer: "number", unit: "Ω" },
    { text: "Auffälligkeiten", answer: "text", required: false },
    { text: "Typenschild", answer: "photo" },
  ];
  checklist = (await call<{ id: string }>("POST", `/organisations/${organisation}/checklists`, { name: "Wiederholungsprüfung", steps }, token)).id;
  await call("POST", `/organisations/${organisation}/checklists`, { name: "Sichtprüfung", steps: steps.slice(0, 1) }, token);
  const made = await call<{ id: string; checklists: { steps: { id: string }[] }[] }>("POST", `/organisations/${organisation}/tickets`, { ...work, checklist_id: checklist }, token);
  ticket = made.id;
  await call("PUT", `/organisations/${organisation}/tickets/${ticket}/steps/${made.checklists[0].steps[0].id}`, { value: false }, token);
  await call("PUT", `/organisations/${organisation}/tickets/${ticket}/photos/${randomUUID()}`, photo(600, 400), token);
  await call("PUT", `/organisations/${organisation}/tickets/${ticket}/photos/${randomUUID()}?step_id=${made.checklists[0].steps[3].id}`, photo(400, 600), token);
  await call("PATCH", `/organisations/${organisation}/tickets/${ticket}`, { state: "waiting", note: "Das Ersatzteil ist bestellt." }, token);
  part = (await call<{ id: string }>("POST", `/organisations/${organisation}/parts`, { name: "Isolationsüberwachungseinrichtung", number: "IMD-160-4711-0815", few: 2 }, token)).id;
  const shelf = await call<{ id: string }>("POST", `/organisations/${organisation}/part-places`, { name: "Servicefahrzeug Niedersachsen" }, token);
  const some = { part_id: part, place_id: shelf.id, count: 1 };
  await call("PUT", `/organisations/${organisation}/part-movements/${randomUUID()}`, { ...some, kind: "arrived", note: "Lieferschein 2026-1187" }, token);
  await call("PUT", `/organisations/${organisation}/tickets/${ticket}/parts/${randomUUID()}`, { ...some, count: 2 }, token);
  await charger.status(4, "SuspendedEV");
  await charger.status(5, "Available");
  const party = Array.from({ length: 3 }, () => "ABCDEFGHJKLMNPQRSTUVWXYZ0123456789"[randomInt(34)]).join("");
  await call("PUT", `/organisations/${organisation}/roaming`, { country: "DE", party }, token);
  await call("POST", `/organisations/${organisation}/partners`, { name: "Ladeinfrastrukturbetreibergesellschaft" }, token);
  await call("PUT", `/organisations/${organisation}/invoice-details`, invoiceDetails, token);
  // A colour that is hard to read on light pages.
  await call("PUT", `/organisations/${organisation}/branding/colour`, { colour: "#c8f31d" }, token);
  await call("PUT", `/organisations/${organisation}/branding/logo`, photo(900, 120), token);
  await call("PUT", `/organisations/${organisation}/sites/${site}/guests`, { reserve: 60 }, token);
  code = (await call<{ guest_code: string }>("GET", `/organisations/${organisation}/stations/${station}`, undefined, token)).guest_code;
  guest = (await payAsGuest(code, 5, "en")).replace(/^\/en/, "");
  await call("POST", `/organisations/${organisation}/api-keys`, { name: "Verbrauchsabrechnungsschnittstelle", role: "technician", days: 30 }, token);
  const events = ["session.started", "session.ended", "session.billed", "alarm.raised", "alarm.closed", "ticket.added", "ticket.changed", "invoice.issued"];
  const address = { url: "https://ladeinfrastrukturbetreibergesellschaft.invalid/schnittstellen/verbrauchsabrechnung", events };
  webhook = (await call<{ id: string }>("POST", `/organisations/${organisation}/webhooks`, address, token)).id;
  await call("POST", `/organisations/${organisation}/webhooks/${webhook}/test`, undefined, token);
  const longest = { name: "Ladeinfrastrukturbetriebsverantwortliche", permissions: ["tickets.work", "network.manage", "prices.manage", "members.manage"] };
  role = (await call<{ own_role: { id: string } }>("POST", `/organisations/${organisation}/roles`, longest, token)).own_role.id;
  await call("PUT", `/organisations/${organisation}/assistant`, { on: true }, token);
  conversation = await newConversation(organisation, "Welche Ladesäulen der Ladeinfrastrukturbetreibergesellschaft waren am häufigsten außer Betrieb?", token);
  const circuits = `/organisations/${organisation}/sites/${site}/circuits`;
  const main = await call<{ id: string }>("POST", circuits, { name: "Hauptverteilung Verwaltungsgebäude", amps: 250 }, token);
  await call("POST", circuits, { name: "Unterverteilung Besucherparkplatz", amps: 63, parent_id: main.id }, token);
});

test.afterAll(() => charger.close());

const publicPages = ["", "/sign-in", "/sign-in/sso", "/sign-in/app?state=x", "/sign-up", "/forgot-password", "/reset-password?token=x", "/verify-email?token=x", "/invitation?token=x", "/map", "/map/{site}", "/charge/{code}/1", "/charge/{code}/5", "{guest}", "/developers", "/developers/organisations", "/developers/sites-and-stations", "/developers/nowhere", "/nowhere"];
const memberPages = [
  "/organisations",
  "/account",
  ...["stations", "stations/map", "stations/bulk", "stations/bulk/{bulk}", "stations/firmware", "stations/firmware/new", "stations/firmware/{campaign}", "stations/settings", "stations/plug-and-charge", "stations/uptime", "stations/uptime/plan", "stations/uptime/{site}", "stations/{station}/uptime", "stations/settings/model?vendor=Voltavia&model=Duo+22", "stations/settings/model?vendor=Voltavia&model=Duo+22&change=yes", "stations/{station}", "stations/{station}/messages", "stations/{station}/codes", "sites/new", "sites/{site}", "sites/{site}/circuits", "sites/{site}/plan", "sites/{site}/plan?change=yes", "sites/{site}/what-if", "analytics/forecast/{site}", "analytics/growth/{site}", "assistant", "assistant/{conversation}", "departures/{site}", "sites/{site}/new-station", "alarms", "alarms?show=over", "tickets", "tickets?show=done", "tickets/new", "tickets/{ticket}", "tickets/checklists", "tickets/checklists/new", "tickets/checklists/{checklist}", "tickets/parts", "tickets/parts/new", "tickets/parts/{part}", "sessions", "sessions/{session}", "sessions/{paid}", "sessions/partners", "sessions/partners?only=wrong", "sessions/partners/sites", "sessions/partners/sites?search=x", "vehicles", "vehicles/{vehicle}", "prices", "price-lists", "price-lists/new", "price-lists/{price_list}", "price-lists/{price_list}?change=yes", "analytics", "analytics?step=week&last=2020-01-31", "revenue", "revenue/ledger", "revenue/payments", "revenue/statements", "cards", "members", "members/roles", "members/roles/new", "members/roles/{role}", "history", "settings", "settings/branding", "settings/roaming", "settings/sso", "settings/api-keys", "settings/webhooks", "settings/webhooks/{webhook}"].map(
    (page) => `/organisations/{id}/${page}`,
  ),
];

async function check(page: Page, path: string) {
  await page.goto(path.replace("{id}", organisation).replace("{site}", site).replace("{station}", station).replace("{session}", session).replace("{paid}", paid).replace("{bulk}", bulk).replace("{campaign}", campaign).replace("{vehicle}", vehicle).replace("{ticket}", ticket).replace("{checklist}", checklist).replace("{part}", part).replace("{price_list}", priceList).replace("{code}", code).replace("{guest}", guest).replace("{role}", role).replace("{webhook}", webhook).replace("{conversation}", conversation));
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByRole("status", { name: /Loading|Wird geladen/ })).toHaveCount(0);
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations.map(({ id, nodes }) => `${id}: ${nodes.map((node) => node.html).join(" ")}`)).toEqual([]);
  const [content, screen] = await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
  expect(content, "nothing is wider than the screen").toBeLessThanOrEqual(screen);
}

for (const look of [
  { lang: "en", colorScheme: "light", viewport: { width: 1280, height: 800 } },
  { lang: "de", colorScheme: "dark", viewport: { width: 360, height: 740 } },
] as const) {
  test.describe(`${look.lang}, ${look.colorScheme}, ${look.viewport.width} px`, () => {
    test.use({ colorScheme: look.colorScheme, viewport: look.viewport });
    for (const path of [...publicPages, ...memberPages]) {
      test(path || "/", async ({ page, context, baseURL }) => {
        await emptyMap(context);
        if (memberPages.includes(path)) {
          await context.addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
        }
        await check(page, `/${look.lang}${path}`);
      });
    }
  });
}

test("the icons and the picture for shared links are there", async ({ page, request }) => {
  await page.goto("/en");
  const tags = page.locator('link[rel*="icon"], meta[property="og:image"]');
  // While the page arrives, some are there twice for a moment.
  await expect(tags).toHaveCount(4);
  const found = await tags.evaluateAll((tags) =>
    tags.map((tag) => new URL(tag.getAttribute("href") ?? tag.getAttribute("content")!, location.href)).map((url) => url.pathname + url.search),
  );
  for (const path of found) {
    const response = await request.get(path);
    expect(response.status(), path).toBe(200);
    expect(response.headers()["content-type"], path).toMatch(/^image\//);
  }
});

test("the menus work with the keyboard", async ({ page, context, baseURL }) => {
  await context.addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  // On a slow device React holds focus events back until the part of the page they go to is
  // interactive. This holds them back every time.
  await page.addInitScript(() => window.addEventListener("focusin", (event) => event.stopPropagation(), true));
  await page.goto(`/en/organisations/${organisation}/members`);
  await expect(page.getByRole("heading", { name: "Members" })).toBeVisible();
  const menu = page.getByRole("button", { name: "MO, account menu" });
  await menu.press("Enter");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Organisations", exact: true })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(menu).toBeFocused();
  await expect(menu).toHaveAttribute("aria-expanded", "false");
  // Tabbing past the end closes it too.
  await menu.press("Enter");
  for (let i = 0; i < 4; i++) await page.keyboard.press("Tab");
  await expect(menu).toHaveAttribute("aria-expanded", "false");
});
