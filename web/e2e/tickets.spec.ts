import { expect, test } from "@playwright/test";
import { Charger } from "./charger";
import { call, linkFromMail, newAddress, newPerson } from "./people";

test("from an alarm to work that is done", async ({ page, browser, baseURL }) => {
  test.setTimeout(90_000);
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const email = newAddress("noah");
  const noah = await newPerson("Noah Petersen", email);
  await call("POST", `/organisations/${id}/invitations`, { email, role: "operator" }, token);
  const invitation = new URL(await linkFromMail(email, "invitation"), "http://web").searchParams.get("token");
  await call("POST", "/invitations/accept", { token: invitation }, noah);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Harbour", address: "Kiel" }, token);
  const added = await call<{ password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Quay 1", identity: "CW-1" }, token);
  const rules = { offline_minutes: null, fault_minutes: 0, unused_days: null, at_risk_minutes: null, email_minutes: null };
  await call("PUT", `/organisations/${id}/alarm-settings`, rules, token);
  const charger = await Charger.connect(id, "CW-1", added.password);
  await charger.status(1, "Faulted", "GroundFailure");

  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  await page.goto(`/en/organisations/${id}/alarms`);
  // The server looks for alarms every 15 seconds.
  await page.getByRole("link", { name: "New ticket for Quay 1" }).click({ timeout: 40_000 });
  await expect(page.getByRole("heading", { name: "New ticket for Quay 1" })).toBeVisible();
  await page.getByRole("button", { name: "Make the ticket" }).click();
  await expect(page.getByText("Please fill this in.")).toBeVisible();
  await page.getByLabel("What is to be done?").fill("Find the ground fault");
  await page.getByLabel("Priority").selectOption("Urgent");
  await page.getByLabel("Who does it").selectOption("Noah Petersen");
  await page.getByRole("button", { name: "Make the ticket" }).click();
  await expect(page.getByRole("heading", { name: "Find the ground fault", level: 1 })).toBeVisible();
  await expect(page.getByText("Mira Kowalski made the ticket")).toBeVisible();
  await expect(page.getByText(/^Faulty \(GroundFailure\)Since/)).toBeVisible();
  const ticket = new URL(page.url()).pathname;

  // The person who does it sees it among their own, and what they write appears for the others.
  const other = await browser.newContext({ baseURL });
  await other.addCookies([{ name: "chargeweave_session", value: noah, url: baseURL! }]);
  const theirs = await other.newPage();
  await theirs.goto(`/en/organisations/${id}/tickets?show=mine`);
  await theirs.getByRole("link", { name: "Find the ground fault" }).click();
  await page.getByLabel("Note").fill("Half a sen");
  await theirs.getByLabel("Note").fill("Water in the plug.\nI'm drying it.");
  await theirs.getByLabel("State").selectOption("In progress");
  await theirs.getByRole("button", { name: "Add to the ticket" }).click();
  await expect(theirs.getByText("State: Open → In progress")).toBeVisible();
  await expect(theirs.getByLabel("Note")).toHaveValue("");
  await expect(page.getByText("Water in the plug.")).toBeVisible();
  // Nobody loses what they are writing, or takes back what the other has changed.
  await expect(page.getByLabel("Note")).toHaveValue("Half a sen");
  await expect(page.getByLabel("State").locator("option:checked")).toHaveText("In progress");
  await page.getByLabel("Note").fill("Thank you");
  await page.getByRole("button", { name: "Add to the ticket" }).click();
  await expect(theirs.getByText("Thank you")).toBeVisible();
  await expect(page.getByText(/State: In progress/)).toHaveCount(0);

  await charger.status(1, "Available");
  await expect(theirs.getByText(/^Faulty \(GroundFailure\)Over since/)).toBeVisible({ timeout: 40_000 });
  await theirs.getByLabel("State").selectOption("Done");
  await theirs.getByRole("button", { name: "Add to the ticket" }).click();
  await expect(theirs.getByText("State: In progress → Done")).toBeVisible();
  charger.close();

  await page.goto(`/en/organisations/${id}/tickets`);
  await expect(page.getByRole("heading", { name: "Nothing to do" })).toBeVisible();
  await page.getByRole("link", { name: "Done", exact: true }).click();
  await expect(page.getByRole("link", { name: "Find the ground fault" })).toHaveAttribute("href", ticket);
  await page.goto(`/en/organisations/${id}/alarms?show=over`);
  await page.getByRole("link", { name: "Ticket #1" }).click();
  await expect(page).toHaveURL(ticket);
  await other.close();
});
