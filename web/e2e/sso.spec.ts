import { execFileSync } from "node:child_process";
import { randomInt } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";
import { call, linkFromMail, newAddress, newPerson, password } from "./people";

const keycloak = process.env.KEYCLOAK_URL;

async function signedIn(page: Page, baseURL: string | undefined, token: string) {
  await page.context().clearCookies();
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
}

test("an owner sets single sign-on up", async ({ page, baseURL }) => {
  const owner = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, owner);
  await signedIn(page, baseURL, owner);
  await page.goto(`/en/organisations/${id}/settings`);
  await page.getByRole("link", { name: "Set up single sign-on" }).click();
  await expect(page.getByText("There are no domains yet.")).toBeVisible();

  const domain = page.getByRole("textbox", { name: "Domain", exact: true });
  await domain.fill("not a domain");
  await page.getByRole("button", { name: "Add domain" }).click();
  await expect(domain).toHaveAttribute("aria-invalid", "true");
  // Nobody can have this one: .invalid is never in the DNS.
  await domain.fill("Nordlicht.invalid");
  await page.getByRole("button", { name: "Add domain" }).click();
  await expect(page.getByText("_chargeweave.nordlicht.invalid")).toBeVisible();
  await page.getByRole("button", { name: "Check now: nordlicht.invalid" }).click();
  await expect(page.getByText(/The DNS (doesn't have this record yet|gives no answer)/)).toBeVisible({ timeout: 15_000 }); // the server waits for 10

  await expect(page.getByText(/\/sso\/callback$/)).toBeVisible();
  await page.getByRole("textbox", { name: "Issuer" }).fill("https://login.invalid");
  await page.getByRole("textbox", { name: "Client ID" }).fill("chargeweave");
  await page.getByLabel("Client secret").fill("x");
  await page.getByLabel("Role of new people").selectOption("Viewer");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Nothing usable was found under this address.")).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Issuer" })).toHaveValue("https://login.invalid");
  await expect(page.getByLabel("Role of new people")).toHaveValue("viewer");

  await page.getByRole("button", { name: "Delete: nordlicht.invalid" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByText("There are no domains yet.")).toBeVisible();
});

test("an address without single sign-on, and a way back that nobody asked for", async ({ page }) => {
  await page.goto("/en/sign-in?next=/en/account");
  await page.getByRole("link", { name: "Sign in with your organisation" }).click();
  await page.getByRole("textbox", { name: "Work email address" }).fill("lena@nobody.example");
  await page.getByRole("button", { name: "Go on" }).click();
  await expect(page.getByText("There is no single sign-on for this address.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Sign in another way" })).toHaveAttribute("href", "/en/sign-in?next=%2Fen%2Faccount");

  await page.goto("/sso/callback?state=x&code=y");
  await expect(page.getByText("Signing in didn't work or took too long.")).toBeVisible();
  await page.goto("/sso/callback?error=access_denied");
  await expect(page.getByText("You weren't signed in there.")).toBeVisible();
});

test.describe("with Keycloak", () => {
  test.skip(!keycloak, "needs interop/keycloak.yaml and KEYCLOAK_URL");

  /** Makes an account there. */
  async function newAccount(email: string, first: string, last: string) {
    const form = { grant_type: "password", client_id: "admin-cli", username: "admin", password: "local-only" };
    const signedIn = await fetch(`${keycloak}/realms/master/protocol/openid-connect/token`, { method: "POST", body: new URLSearchParams(form) });
    const { access_token } = (await signedIn.json()) as { access_token: string };
    const made = await fetch(`${keycloak}/admin/realms/nordlicht/users`, {
      method: "POST",
      headers: { Authorization: `Bearer ${access_token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ username: email, email, emailVerified: true, firstName: first, lastName: last, enabled: true, credentials: [{ type: "password", value: password }] }),
    });
    expect(made.status).toBe(201);
  }

  async function signInThere(page: Page, email: string) {
    await expect(page).toHaveURL(/^http:\/\/keycloak\.localhost/);
    // The address is filled in already.
    await expect(page.locator("#username")).toHaveValue(email);
    await page.locator("#password").fill(password);
    await page.locator("#kc-login").click();
  }

  test("members sign in with their organisation's accounts", async ({ page, baseURL, browser }) => {
    test.slow();
    const domain = `nordlicht-${Date.now().toString(36)}${randomInt(1e6)}.example`;
    const [mira, lena] = [`mira@${domain}`, `lena@${domain}`];
    const owner = await newPerson("Mira Kowalski", mira);
    const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, owner);
    await newAccount(mira, "Mira", "Kowalski");
    await newAccount(lena, "Lena", "Brandt");
    await call("POST", `/organisations/${id}/sso/domains`, { domain }, owner);
    // The DNS knows nothing of .example, so the database is told that it does.
    const proven = `UPDATE organisation_domains SET proven_at = now() WHERE domain = '${domain}'`;
    execFileSync("docker", ["compose", "exec", "-T", "postgres", "psql", "-qU", "chargeweave", "-c", proven], { cwd: process.env.COMPOSE_DIR ?? ".." });

    await signedIn(page, baseURL, owner);
    await page.goto(`/en/organisations/${id}/settings/sso`);
    await page.getByRole("textbox", { name: "Issuer" }).fill(`${keycloak}/realms/nordlicht`);
    await page.getByRole("textbox", { name: "Client ID" }).fill("chargeweave");
    await page.getByLabel("Client secret").fill("local-only");
    await page.getByLabel("Role of new people").selectOption("Viewer");
    await page.getByRole("button", { name: "Save" }).click();
    await expect(page.getByText("Saved. Now try it.")).toBeVisible();
    await page.getByRole("button", { name: "Sign in with it" }).click();
    await signInThere(page, mira);
    await expect(page.getByText(/It has worked since/)).toBeVisible();

    await page.getByRole("button", { name: "Require single sign-on" }).click();
    await expect(page.getByText("Members get in only with single sign-on.")).toBeVisible();

    // Somebody who has never been here, in a browser of their own.
    const other = await (await browser.newContext({ baseURL })).newPage();
    await other.goto("/en/sign-in");
    await other.getByRole("link", { name: "Sign in with your organisation" }).click();
    await other.getByRole("textbox", { name: "Work email address" }).fill(lena);
    await other.getByRole("button", { name: "Go on" }).click();
    await signInThere(other, lena);
    await expect(other.getByRole("heading", { level: 1, name: "Your organisations" })).toBeVisible();
    await other.getByRole("link", { name: /Nordlicht Laden/ }).click();
    await expect(other).toHaveURL(new RegExp(`/en/organisations/${id}/stations`));
    // With a password she is asked to come the other way.
    await call("POST", "/auth/forgot-password", { email: lena });
    const reset = new URL(await linkFromMail(lena, "reset-password"), "http://web");
    await call("POST", "/auth/reset-password", { token: reset.searchParams.get("token"), password });
    const { token } = await call<{ token: string }>("POST", "/auth/sign-in", { email: lena, password });
    await other.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
    await other.goto(`/en/organisations/${id}`);
    await expect(other.getByText("This organisation wants its members to sign in with its own accounts.")).toBeVisible();
    await expect(other.getByRole("textbox", { name: "Work email address" })).toHaveValue(lena);
    await other.getByRole("button", { name: "Go on" }).click();
    // Keycloak still knows her.
    await expect(other).toHaveURL(new RegExp(`/en/organisations/${id}/stations`));

    // The technician app begins, the browser signs in, and only the app can finish it.
    const began = await call<{ url: string; browser_token: string }>("POST", "/auth/sso", { email: lena, locale: "en", app: true });
    // The page leaves for the app at once, which would interrupt waiting for all of it.
    await other.goto(began.url, { waitUntil: "commit" });
    const link = await other.getByRole("link", { name: "Open Chargeweave Field" }).getAttribute("href");
    expect(link).toMatch(/^chargeweave-field:\/\/sign-in\?/);
    const { state, code } = Object.fromEntries(new URL(link!).searchParams);
    const finish = (browser_token: string) => call<{ token: string }>("POST", "/auth/sso/finish", { state, code, browser_token });
    await expect(finish("of another app")).rejects.toThrow("sso_failed");
    const onThePhone = await finish(began.browser_token);
    await call("GET", `/organisations/${id}/tickets`, undefined, onThePhone.token);

    await page.getByRole("button", { name: "End single sign-on" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "End single sign-on" }).click();
    await expect(page.getByRole("button", { name: "Sign in with it" })).toBeHidden();
    await other.reload();
    await expect(other).toHaveURL(/\/en\/sign-in/);
  });
});
