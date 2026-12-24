import { randomInt } from "node:crypto";
import { expect, test, type Browser, type Page } from "@playwright/test";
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
