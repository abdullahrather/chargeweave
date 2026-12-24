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
