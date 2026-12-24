import { randomInt } from "node:crypto";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Browser, type Page } from "@playwright/test";
import { Charger } from "./charger";
import { call, newAddress, newPerson } from "./people";

const some = (letters: string, count: number) => Array.from({ length: count }, () => letters[randomInt(letters.length)]).join("");
const LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";

/** An owner on the roaming page of a new organisation, which nobody else has the party ID of. */
async function owner(browser: Browser, baseURL: string, name: string): Promise<Page> {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name }, token);
  const context = await browser.newContext();
  await context.addCookies([{ name: "chargeweave_session", value: token, url: baseURL }]);
  const page = await context.newPage();
  await page.goto(`/en/organisations/${id}/settings`);
  await page.getByRole("link", { name: "Partners" }).click();
  await page.getByLabel("Country").fill(some(LETTERS, 2));
  await page.getByLabel("Party ID").fill(some(LETTERS, 3));
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Invite a partner" })).toBeVisible();
  return page;
}

test("two networks become partners, and part again", async ({ browser, baseURL }) => {
  test.slow();
  const [one, two] = await Promise.all([owner(browser, baseURL!, "Nordlicht Laden"), owner(browser, baseURL!, "Südwind Laden")]);
  await one.getByLabel("Name of the partner").first().fill("Südwind");
  await one.getByRole("button", { name: "Invite", exact: true }).click();
  await expect(one.getByText("Give these to Südwind")).toBeVisible();
  const [url, token] = await one.locator("code").allTextContents();

  const join = two.locator("section").filter({ has: two.getByRole("heading", { name: "Take up an invitation" }) });
  const fill = async (token: string) => {
    await join.getByLabel("Name of the partner").fill("Nordlicht");
    await join.getByLabel("Address for OCPI versions").fill(url);
    await join.getByLabel("Token").fill(token);
    await join.getByRole("button", { name: "Connect" }).click();
  };
  await fill("not-the-token");
  await expect(join.getByText(/can't be reached or refused the token/)).toBeVisible();
  await fill(token);
  await expect(join.getByText("You are connected.")).toBeVisible();
  await expect(two.getByText(/has stations · Nordlicht Laden/)).toBeVisible();

  await one.reload();
  await expect(one.getByText(/^Connected · /)).toBeVisible();
  await one.getByRole("button", { name: "End: Südwind" }).click();
  await one.getByRole("dialog").getByRole("button", { name: "End" }).click();
  await expect(one.getByText("Ended", { exact: true })).toBeVisible();
  await two.reload();
  await expect(two.getByText("Ended", { exact: true })).toBeVisible();
});

test("a site is shown to partners, and hidden again", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const position = { latitude: 52.38, longitude: 9.73 };
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Harbour", address: "Hannover", position }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  await page.goto(`/en/organisations/${id}/sites/${site.id}`);
  const section = page.locator("section section").filter({ has: page.getByRole("heading", { name: "Roaming partners" }) });
  await section.getByLabel("Street and number").fill("Lange Laube 7");
  await section.getByLabel("City").fill("Wien");
  await section.getByLabel("Country").selectOption("Austria");
  await section.getByRole("button", { name: "Show to partners", exact: true }).click();
  // The postal code is missing, and nothing else has to be typed again.
  await expect(section.getByLabel("Postal code")).toHaveAttribute("aria-invalid", "true");
  await expect(section.getByLabel("City")).toHaveValue("Wien");
  await expect(section.getByLabel("Country")).toHaveValue("AUT");
  await section.getByLabel("Postal code").fill("1010");
  await section.getByRole("button", { name: "Show to partners", exact: true }).click();
  await expect(section.getByText("Partners see this site.")).toBeVisible();
  await page.reload();
  await expect(section.getByLabel("Country")).toHaveValue("AUT");
  await section.getByRole("button", { name: "Don't show it to partners any more" }).click();
  await expect(section.getByRole("button", { name: "Show to partners", exact: true })).toBeVisible();
});

test("a card may charge at partners' stations", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  await page.goto(`/en/organisations/${id}/cards`);
  const box = page.getByRole("checkbox", { name: /Charge at roaming partners too/ });
  // There is nobody to share it with.
  await expect(page.getByRole("button", { name: "Add the card" })).toBeVisible();
  await expect(box).toBeHidden();
  await call("PUT", `/organisations/${id}/roaming`, { country: some(LETTERS, 2), party: some(LETTERS, 3) }, token);
  await page.reload();
  await page.getByRole("textbox", { name: "Label" }).fill("Van 7");
  await box.check();
  await page.getByRole("button", { name: "Add the card" }).click();
  // The number is missing, and the box stays as it was.
  await expect(page.getByLabel("Card number")).toHaveAttribute("aria-invalid", "true");
  await expect(box).toBeChecked();
  await page.getByLabel("Card number").fill("04A1B2C3");
  await page.getByRole("button", { name: "Add the card" }).click();
  await expect(page.getByText("Also at partners")).toBeVisible();
  // Blocking it changes nothing else.
  await page.getByRole("button", { name: "Block: Van 7" }).click();
  await expect(page.getByRole("button", { name: "Unblock: Van 7" })).toBeVisible();
  await expect(page.getByText("Also at partners")).toBeVisible();
  await page.getByRole("button", { name: "Not at partners any more: Van 7" }).click();
  await expect(page.getByRole("button", { name: "Allow at partners: Van 7" })).toBeVisible();
});

test("a card charges at a partner's station, and the bill comes", async ({ page, baseURL }) => {
  test.slow();
  // One has the station, the other the card.
  const [there, here] = await Promise.all(
    ["Südwind Laden", "Nordlicht Laden"].map(async (name) => {
      const token = await newPerson("Mira Kowalski", newAddress("mira"));
      const { id } = await call<{ id: string }>("POST", "/organisations", { name }, token);
      await call("PUT", `/organisations/${id}/roaming`, { country: some(LETTERS, 2), party: some(LETTERS, 3) }, token);
      return { base: `/organisations/${id}`, id, token };
    }),
  );
  const position = { latitude: 52.38, longitude: 9.73 };
  const site = await call<{ id: string }>("POST", `${there.base}/sites`, { name: "Harbour", address: "Hannover", position }, there.token);
  const station = await call<{ id: string; password: string }>("POST", `${there.base}/sites/${site.id}/stations`, { name: "Quay", identity: "CW-1" }, there.token);
  await call("PUT", `${there.base}/stations/${station.id}/outlet`, { outlet: { plug: "type_2", kilowatts: 22 } }, there.token);
  const prices = { currency: "EUR", tax_percent: 19, idle_free_minutes: 0, parts: [{ kind: "energy", price: 0.595 }] };
  const list = await call<{ id: string }>("POST", `${there.base}/price-lists`, { name: "Usual", prices }, there.token);
  await call("PUT", `${there.base}/usual-price-list`, { price_list_id: list.id }, there.token);
  const address = { street: "Lange Laube 7", postal_code: "30159", city: "Hannover", country: "DEU" };
  await call("PUT", `${there.base}/sites/${site.id}/roaming`, { address }, there.token);
  const charger = await Charger.connect(there.id, "CW-1", station.password);
  let idTag: unknown;
  charger.answer = (action, payload) => {
    if (action === "RemoteStartTransaction") idTag = payload.idTag;
    return { status: "Accepted" };
  };
  await charger.status(1, "Available");
  await call("POST", `${here.base}/cards`, { number: "04A1B2C3", label: "Van 7", at_partners: true }, here.token);
  const invited = await call<{ url: string; token: string }>("POST", `${here.base}/partners`, { name: "Südwind" }, here.token);
  await call("POST", `${there.base}/partners/join`, { name: "Nordlicht", url: invited.url, token: invited.token }, there.token);

  await page.context().addCookies([{ name: "chargeweave_session", value: here.token, url: baseURL! }]);
  const fine = async () => expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  await expect(async () => {
    await page.goto(`/en/organisations/${here.id}/sessions/partners/sites?search=hannover`);
    await expect(page.getByText("1 of 1 free")).toBeVisible({ timeout: 1000 });
  }).toPass({ timeout: 60_000 });
  await page.getByRole("link", { name: "Harbour" }).click();
  await expect(page.getByText("€0.50 without tax")).toBeVisible();
  await expect(page.getByLabel("Charging point")).toContainText("Type 2 · 22 kW");
  await fine();
  await page.getByRole("button", { name: "Start charging" }).click();
  await expect(page.getByText("The station starts charging.")).toBeVisible({ timeout: 20_000 });

  const since = new Date();
  const { transactionId } = await charger.call("StartTransaction", { connectorId: 1, idTag, meterStart: 1000, timestamp: since.toISOString() });
  await charger.status(1, "Charging");
  await page.goto(`/en/organisations/${here.id}/sessions`);
  await page.getByRole("link", { name: "At partners" }).click();
  // The page reads itself again until the partner has told of it.
  await expect(page.getByText("Charging now")).toBeVisible({ timeout: 60_000 });
  await expect(page.getByText("Südwind · Van 7")).toBeVisible();
  await fine();
  await page.getByRole("button", { name: "Stop charging" }).click();
  await expect(page.getByText("The station stops charging.")).toBeVisible({ timeout: 20_000 });

  await charger.stop(transactionId as number, 10_000);
  await charger.status(1, "Available");
  await expect(page.getByText("€5.95")).toBeVisible({ timeout: 90_000 });
  await expect(page.getByText("€5.00 without tax")).toBeVisible();
  await expect(page.getByText("There is no session without a bill.")).toBeVisible();
  await fine();
  await page.getByRole("link", { name: "Only those with a problem" }).click();
  await expect(page.getByText(/Nothing is wrong with any bill/)).toBeVisible();
  charger.close();
});
