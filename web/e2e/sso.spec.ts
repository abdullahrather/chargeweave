import { execFileSync } from "node:child_process";
import { randomInt } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";
import { call, linkFromMail, newAddress, newPerson, password } from "./people";

const keycloak = process.env.KEYCLOAK_URL;

async function signedIn(page: Page, baseURL: string | undefined, token: string) {
  await page.context().clearCookies();
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
}

/** The DNS knows nothing of .example, so the database is told that it does. */
function proveInDatabase(domain: string) {
  const proven = `UPDATE organisation_domains SET proven_at = now() WHERE domain = '${domain}'`;
  execFileSync("docker", ["compose", "exec", "-T", "postgres", "psql", "-qU", "chargeweave", "-c", proven], { cwd: process.env.COMPOSE_DIR ?? ".." });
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
  await expect(page.getByText("Nothing usable was found there.")).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Issuer" })).toHaveValue("https://login.invalid");
  await expect(page.getByLabel("Role of new people")).toHaveValue("viewer");

  await page.getByLabel("Protocol").selectOption("SAML 2.0");
  await expect(page.getByText(/\/sso\/saml$/)).toBeVisible();
  const metadata = page.getByRole("textbox", { name: "Metadata" });
  await page.getByRole("button", { name: "Save" }).click();
  await expect(metadata).toHaveAttribute("aria-invalid", "true");
  await metadata.fill("<not><metadata/></not>");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Nothing usable was found there.")).toBeVisible();
  await expect(metadata).toHaveValue("<not><metadata/></not>");

  await page.getByRole("button", { name: "Delete: nordlicht.invalid" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByText("There are no domains yet.")).toBeVisible();
});

test("a provider says who the members are", async ({ page, baseURL }) => {
  const owner = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, owner);
  const domain = `nordlicht-${Date.now().toString(36)}${randomInt(1e6)}.example`;
  await call("POST", `/organisations/${id}/sso/domains`, { domain }, owner);
  proveInDatabase(domain);
  // The section is there once there is a provider, whose metadata can be a text.
  const certificate = execFileSync("openssl", ["req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "/dev/null", "-subj", "/CN=x", "-days", "2"], { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] });
  const metadata_text = `<EntityDescriptor xmlns="urn:oasis:names:tc:SAML:2.0:metadata" entityID="https://login.example"><IDPSSODescriptor protocolSupportEnumeration="urn:oasis:names:tc:SAML:2.0:protocol"><KeyDescriptor><KeyInfo xmlns="http://www.w3.org/2000/09/xmldsig#"><X509Data><X509Certificate>${certificate.replace(/-----[A-Z ]+-----/g, "")}</X509Certificate></X509Data></KeyInfo></KeyDescriptor><SingleSignOnService Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect" Location="https://login.example/"/></IDPSSODescriptor></EntityDescriptor>`;
  await call("PUT", `/organisations/${id}/sso/provider`, { kind: "saml", metadata_text, new_people: null }, owner);

  await signedIn(page, baseURL, owner);
  await page.goto(`/en/organisations/${id}/settings/sso`);
  await page.getByRole("button", { name: "Turn on" }).click();
  const shown = page.locator("code").filter({ hasText: /^cws_/ });
  await expect(shown).toBeVisible();
  await expect(page.getByText("Not used yet")).toBeVisible();
  const ask = async (method: string, path: string, body?: unknown) => {
    const headers = { Authorization: `Bearer ${await shown.textContent()}`, "Content-Type": "application/scim+json" };
    const answer = await fetch(`${process.env.API_URL ?? "http://localhost:8400"}/scim/v2/${path}`, { method, headers, body: JSON.stringify(body) });
    expect(answer.ok).toBe(true);
    return (await answer.json()) as { id: string };
  };
  const lena = await ask("POST", "Users", { userName: `lena@${domain}`, displayName: "Lena Brandt", roles: [{ value: "operator" }] });
  await page.goto(`/en/organisations/${id}/members`);
  await expect(page.getByText(`lena@${domain}`)).toBeVisible();
  await page.goto(`/en/organisations/${id}/settings/sso`);
  await expect(page.getByText("Last used")).toBeVisible();
  // The token is shown only once.
  await expect(shown).toBeHidden();
  await page.getByRole("button", { name: "New token" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "New token" }).click();
  await expect(shown).toBeVisible();
  await ask("PATCH", `Users/${lena.id}`, { Operations: [{ op: "replace", value: { active: false } }] });
  await page.getByRole("button", { name: "Turn off" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Turn off" }).click();
  await expect(page.getByRole("button", { name: "Turn on" })).toBeVisible();
  await page.goto(`/en/organisations/${id}/members`);
  await expect(page.getByRole("main").getByText("Mira Kowalski").first()).toBeVisible();
  await expect(page.getByText(`lena@${domain}`)).toBeHidden();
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
  const answer = await page.request.post("/sso/saml", { form: { SAMLResponse: "x", RelayState: "x" }, maxRedirects: 0 });
  expect([answer.status(), answer.headers().location]).toEqual([303, "/sso/callback?state=x&error=sso_failed"]);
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

  async function signInThere(page: Page, email: string, filledIn = true) {
    await expect(page).toHaveURL(/^http:\/\/keycloak\.localhost/);
    // With OpenID Connect, the address is there already.
    if (filledIn) await expect(page.locator("#username")).toHaveValue(email);
    else await page.locator("#username").fill(email);
    await page.locator("#password").fill(password);
    await page.locator("#kc-login").click();
  }

  /** An organisation with a domain, whose people have accounts there. */
  async function newOrganisation() {
    const domain = `nordlicht-${Date.now().toString(36)}${randomInt(1e6)}.example`;
    const [mira, lena] = [`mira@${domain}`, `lena@${domain}`];
    const owner = await newPerson("Mira Kowalski", mira);
    const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, owner);
    await newAccount(mira, "Mira", "Kowalski");
    await newAccount(lena, "Lena", "Brandt");
    await call("POST", `/organisations/${id}/sso/domains`, { domain }, owner);
    proveInDatabase(domain);
    return { mira, lena, owner, id };
  }

  test("members sign in with their organisation's accounts", async ({ page, baseURL, browser }) => {
    test.slow();
    const { mira, lena, owner, id } = await newOrganisation();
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

  test("members sign in with SAML", async ({ page, baseURL, browser }) => {
    test.slow();
    const { mira, lena, owner, id } = await newOrganisation();
    await signedIn(page, baseURL, owner);
    await page.goto(`/en/organisations/${id}/settings/sso`);
    await page.getByLabel("Protocol").selectOption("SAML 2.0");
    await page.getByRole("textbox", { name: "Metadata" }).fill(`${keycloak}/realms/nordlicht/protocol/saml/descriptor`);
    await page.getByLabel("Role of new people").selectOption("Viewer");
    await page.getByRole("button", { name: "Save" }).click();
    await expect(page.getByText("Saved. Now try it.")).toBeVisible();
    await page.getByRole("button", { name: "Sign in with it" }).click();
    await signInThere(page, mira, false);
    await expect(page.getByText(/It has worked since/)).toBeVisible();
    await expect(page.getByLabel("Protocol")).toHaveValue("saml");

    // Somebody who has never been here, in a browser of their own.
    const other = await (await browser.newContext({ baseURL })).newPage();
    await other.goto("/en/sign-in/sso");
    await other.getByRole("textbox", { name: "Work email address" }).fill(lena);
    await other.getByRole("button", { name: "Go on" }).click();
    await signInThere(other, lena, false);
    await expect(other.getByRole("heading", { level: 1, name: "Your organisations" })).toBeVisible();
    await other.getByRole("link", { name: /Nordlicht Laden/ }).click();
    await expect(other).toHaveURL(new RegExp(`/en/organisations/${id}/stations`));

    // The technician app begins, and the browser leads back to it.
    const began = await call<{ url: string; browser_token: string }>("POST", "/auth/sso", { email: lena, locale: "en", app: true });
    await other.goto(began.url, { waitUntil: "commit" });
    const link = await other.getByRole("link", { name: "Open Chargeweave Field" }).getAttribute("href");
    const { state, code } = Object.fromEntries(new URL(link!).searchParams);
    await call("POST", "/auth/sso/finish", { state, code, browser_token: began.browser_token });
  });
});
