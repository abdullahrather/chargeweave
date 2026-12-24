import { expect, test, type Page } from "@playwright/test";
import { linkFromMail, newAddress, newPerson, password } from "./people";

/** A field by its label. Next.js keeps the page before in the document, hidden. */
function field(page: Page, label: string) {
  return page.getByLabel(label).filter({ visible: true });
}

async function signIn(page: Page, email: string) {
  await field(page, "Email address").fill(email);
  await field(page, "Password").fill(password);
  await page.getByRole("main").getByRole("button", { name: "Sign in", exact: true }).click();
}

test("from signing up to working together in an organisation", async ({ page, browser }) => {
  const mira = newAddress("mira");
  await page.goto("/en");
  await page.getByRole("link", { name: "Sign in" }).click();
  // The start page has a link to create an account too.
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await page.getByRole("link", { name: "Create account" }).click();
  await field(page, "Name").fill("Mira Kowalski");
  await field(page, "Email address").fill(mira);
  await field(page, "Password").fill("short");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText("Please use at least 10 characters.")).toBeVisible();
  await expect(field(page, "Email address")).toHaveValue(mira);
  await field(page, "Password").fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText(`We've sent a link to ${mira}`)).toBeVisible();

  await page.goto(await linkFromMail(mira, "verify-email"));
  await page.getByRole("button", { name: "Confirm my email address" }).click();
  await expect(page.getByText("Your email address is confirmed.")).toBeVisible();
  await page.getByRole("main").getByRole("link", { name: "Sign in" }).click();
  await signIn(page, mira);
  await expect(page.getByRole("heading", { name: "Your organisations" })).toBeVisible();

  await field(page, "Name of the organisation").fill("Nordlicht Laden");
  await page.getByRole("button", { name: "Create organisation" }).click();
  await expect(page.getByRole("heading", { name: "No sites yet" })).toBeVisible();
  await page.getByRole("link", { name: "Members" }).click();
  await expect(page.getByText("Mira Kowalski (you)")).toBeVisible();

  // The only owner can't leave.
  await page.getByRole("button", { name: "Leave" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Leave" }).click();
  await expect(page.getByText("needs at least one owner")).toBeVisible();
  await page.getByRole("button", { name: "Cancel" }).click();

  const jonas = newAddress("jonas");
  await newPerson("Jonas Brandt", jonas);
  await field(page, "Email address").fill(jonas);
  await page.getByRole("radio", { name: "Operator" }).check();
  await page.getByRole("button", { name: "Send invitation" }).click();
  await expect(page.getByText(`The invitation to ${jonas} is on its way.`)).toBeVisible();
  await expect(page.getByRole("button", { name: `Take back the invitation to ${jonas}` })).toBeVisible();

  // Jonas opens the link in another browser, signs in on the way and is back at the invitation.
  const other = await (await browser.newContext()).newPage();
  await other.goto(await linkFromMail(jonas, "invitation"));
  await other.getByRole("main").getByRole("link", { name: "Sign in" }).click();
  await signIn(other, jonas);
  await other.getByRole("button", { name: "Accept the invitation" }).click();
  await other.getByRole("link", { name: "Members" }).click();
  await expect(other.getByText("Jonas Brandt (you)")).toBeVisible();
  // No tools of an owner.
  await expect(other.getByRole("button", { name: "Send invitation" })).toHaveCount(0);
  await expect(other.getByRole("link", { name: "Settings" })).toHaveCount(0);
  await other.goto(other.url().replace("/members", "/settings"));
  await expect(other.getByRole("heading", { name: "This page doesn't exist" })).toBeVisible();

  await page.reload();
  await field(page, "Role of Jonas Brandt").selectOption("Viewer");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Saved")).toBeVisible();
  await page.getByRole("button", { name: "Remove: Jonas Brandt" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Remove" }).click();
  await expect(page.getByText("Jonas Brandt")).toHaveCount(0);

  await page.getByRole("link", { name: "Settings" }).click();
  await field(page, "Name of the organisation").fill("Südwind Laden");
  await page.getByRole("button", { name: "Save the name" }).click();
  await expect(page.getByRole("button", { name: "Südwind Laden, switch organisation" })).toBeVisible();

  await page.getByRole("link", { name: "History" }).click();
  await expect(page.getByRole("main").getByRole("listitem").filter({ hasText: "Mira Kowalski" }).first()).toContainText(
    "Mira Kowalski renamed the organisation from Nordlicht Laden to Südwind Laden",
  );
  await expect(page.getByText(`Mira Kowalski removed ${jonas}`)).toBeVisible();
  // The same page in German.
  await page.getByRole("link", { name: "Deutsch" }).click();
  await expect(page.getByText(`Mira Kowalski hat ${jonas} entfernt`)).toBeVisible();

  await page.getByRole("button", { name: "MK, Kontomenü" }).click();
  await page.getByRole("button", { name: "Abmelden" }).click();
  await expect(page).toHaveURL(/\/de$/);
  await page.goto("/de/organisations");
  await expect(page).toHaveURL(/\/de\/sign-in\?next=/);
});

test("a forgotten password", async ({ page }) => {
  const mira = newAddress("mira");
  await newPerson("Mira Kowalski", mira);
  await page.goto("/en/forgot-password");
  await field(page, "Email address").fill(mira);
  await page.getByRole("button", { name: "Send the link" }).click();
  await expect(page.getByText("a link is on its way")).toBeVisible();
  await page.goto(await linkFromMail(mira, "reset-password"));
  await field(page, "New password").fill("another pass phrase");
  await page.getByRole("button", { name: "Save the new password" }).click();
  await expect(page.getByText("Your new password is saved.")).toBeVisible();
  await page.reload();
  await field(page, "New password").fill("another pass phrase");
  await page.getByRole("button", { name: "Save the new password" }).click();
  await expect(page.getByText("This link doesn't work any more.")).toBeVisible();
});
