import AxeBuilder from "@axe-core/playwright";
import { expect, test, type BrowserContext, type Page } from "@playwright/test";
import { emptyMap } from "./map";
import { call, linkFromMail, newAddress, newPerson } from "./people";

let owner: string;
let viewer: string;
let base: string;

test.beforeAll(async () => {
  owner = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, owner);
  base = `/organisations/${id}`;
  for (const [name, address] of [["Hafenparkhaus", "Kaistraße 4, 24103 Kiel"], ["Betriebshof Nord", "Werftweg 12, 24148 Kiel"]]) {
    const site = await call<{ id: string }>("POST", `${base}/sites`, { name, address }, owner);
    for (const n of [1, 2]) await call("POST", `${base}/sites/${site.id}/stations`, { name: `Deck ${n}`, identity: `${name[0]}-${n}` }, owner);
  }
  await call("POST", `${base}/cards`, { number: "04A1B2C3", label: "Van 7" }, owner);
  const lena = newAddress("lena");
  await call("POST", `${base}/invitations`, { email: lena, role: "viewer" }, owner);
  viewer = await newPerson("Lena Voss", lena);
  const invitation = new URL(await linkFromMail(lena, "invitation"), "http://web").searchParams.get("token");
  await call("POST", "/invitations/accept", { token: invitation }, viewer);
});

async function signedIn(context: BrowserContext, baseURL: string, token: string) {
  await emptyMap(context);
  await context.addCookies([{ name: "chargeweave_session", value: token, url: baseURL }]);
  return context.newPage();
}

/** By the keys. They do nothing until the page is interactive, which takes a moment on a busy computer. */
async function open(page: Page) {
  await expect(async () => {
    await page.keyboard.press("Control+k");
    await expect(page.getByRole("dialog")).toBeVisible({ timeout: 500 });
  }).toPass();
}

test("everything is a few keys away", async ({ context, baseURL }) => {
  const page = await signedIn(context, baseURL!, owner);
  await page.goto(`/en${base}/members`);
  await expect(page.getByRole("heading", { name: "Members" })).toBeVisible();
  const input = page.getByRole("dialog").getByRole("combobox", { name: "Name, address, identity or page" });
  const options = page.getByRole("dialog").getByRole("option");
  const selected = page.getByRole("dialog").getByRole("option", { selected: true });

  // A page, by the arrows.
  await open(page);
  await expect(input).toBeFocused();
  await expect(selected).toHaveText("Stations");
  await page.keyboard.press("ArrowDown");
  await expect(selected).toHaveText("Alarms");
  await expect(input).toHaveAttribute("aria-activedescendant", (await selected.getAttribute("id"))!);
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Alarms", level: 1 })).toBeVisible();

  // A station, by words from its name and its site.
  await open(page);
  await expect(input).toHaveValue("");
  await input.fill("nord deck 2");
  await expect(options).toHaveText(["Deck 2Betriebshof Nord · B-2"]);
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations.map(({ id, nodes }) => `${id}: ${nodes.map((node) => node.html).join(" ")}`)).toEqual([]);
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Deck 2", level: 1 })).toBeVisible();

  // A card, by a click.
  await page.getByRole("button", { name: "Search or go to" }).click();
  await input.fill("04a1");
  await options.filter({ hasText: "Van 7" }).click();
  await expect(page).toHaveURL(/cards\?search=04A1B2C3$/);

  await open(page);
  await input.fill("nowhere at all");
  await expect(page.getByText("Nothing has all these words.")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(input).toBeHidden();
});

test("Enter before the answer goes to what comes, and a failure says so", async ({ context, baseURL }) => {
  const page = await signedIn(context, baseURL!, owner);
  await page.goto(`/en${base}/members`);
  await expect(page.getByRole("heading", { name: "Members" })).toBeVisible();
  const input = page.getByRole("dialog").getByRole("combobox");
  await open(page);
  await input.fill("hafen deck 1");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Deck 1", level: 1 })).toBeVisible();

  await page.route("**/search?*", (route) => route.abort());
  await open(page);
  await input.fill("sta");
  await expect(page.getByText("The search doesn't work right now.")).toBeVisible();
  await expect(page.getByRole("dialog").getByRole("option", { name: "Stations", exact: true })).toBeVisible();
});

test("viewers find what they may see", async ({ context, baseURL }) => {
  const page = await signedIn(context, baseURL!, viewer);
  await page.goto(`/en${base}/members`);
  await expect(page.getByRole("heading", { name: "Members" })).toBeVisible();
  await open(page);
  await expect(page.getByRole("dialog").getByRole("option")).toHaveText(["Stations", "Alarms", "Tickets", "Charging sessions", "Analytics", "Vehicles", "Prices", "Price lists", "Revenue", "Members", "Stations on the map", "Uptime", "All organisations"]);
  await page.getByRole("dialog").getByRole("combobox").fill("04a1");
  await expect(page.getByText("Nothing has all these words.")).toBeVisible();
});
