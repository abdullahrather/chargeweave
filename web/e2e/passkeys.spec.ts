import { expect, test } from "@playwright/test";
import { newAddress, newPerson } from "./people";

test("a passkey is added, signs in without an address, and is deleted", async ({ page, baseURL, context }) => {
  // Chromium's own stand-in for a phone or computer that checks who is there.
  const browser = await context.newCDPSession(page);
  await browser.send("WebAuthn.enable");
  const { authenticatorId } = await browser.send("WebAuthn.addVirtualAuthenticator", {
    options: { protocol: "ctap2", transport: "internal", hasResidentKey: true, hasUserVerification: true, isUserVerified: true, automaticPresenceSimulation: true },
  });
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  await context.addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  await page.goto("/en/organisations");
  await page.getByRole("button", { name: /account menu/ }).click();
  await page.getByRole("link", { name: "Your account" }).click();
  await expect(page.getByText("You have no passkeys yet.")).toBeVisible();

  const name = page.getByRole("textbox", { name: "Name", exact: true });
  await page.getByRole("button", { name: "Add passkey" }).click();
  await expect(name).toHaveAttribute("aria-invalid", "true");
  await name.fill("Work laptop");
  await page.getByRole("button", { name: "Add passkey" }).click();
  await expect(page.getByText("Your passkey is ready.")).toBeVisible();
  await expect(page.getByText("never used")).toBeVisible();
  // The same device again.
  await name.fill("Once more");
  await page.getByRole("button", { name: "Add passkey" }).click();
  await expect(page.getByText("This device already has a passkey for your account.")).toBeVisible();

  await context.clearCookies();
  await page.goto("/en/sign-in?next=/en/account");
  await page.getByRole("button", { name: "Sign in with a passkey" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Your account" })).toBeVisible();
  await expect(page.getByText("last used on")).toBeVisible();

  await page.getByRole("button", { name: "Delete: Work laptop" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByText("You have no passkeys yet.")).toBeVisible();

  // The device still offers it, but nobody gets in with it.
  await context.clearCookies();
  await page.goto("/en/sign-in");
  await page.getByRole("button", { name: "Sign in with a passkey" }).click();
  await expect(page.getByText("This passkey isn't known here.")).toBeVisible();
  // Someone who doesn't look at the camera, or presses Cancel.
  await browser.send("WebAuthn.setUserVerified", { authenticatorId, isUserVerified: false });
  await page.getByRole("button", { name: "Sign in with a passkey" }).click();
  await expect(page.getByText("That didn't happen")).toBeVisible();
});
