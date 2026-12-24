import { expect, test } from "@playwright/test";
import { call, linkFromMail, newAddress, newPerson } from "./people";

test("a role of the organisation's own allows what is chosen, and nobody gives more than they have", async ({ page, browser, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  await page.goto(`/en/organisations/${id}/members`);
  await page.getByRole("link", { name: "Roles" }).click();
  await expect(page.getByRole("heading", { name: "Technician" })).toBeVisible();

  const add = async (name: string, ...permissions: string[]) => {
    await page.getByRole("link", { name: "New role" }).click();
    await page.getByLabel("Name of the role").fill(name);
    for (const permission of permissions) await page.getByRole("checkbox", { name: new RegExp(`^${permission}`) }).check();
    await page.getByRole("button", { name: "Save" }).click();
  };
  await add("Office", "Members and roles", "Tickets and alarms");
  await expect(page.getByRole("heading", { name: "Office" })).toBeVisible();
  // What was chosen stays when the name is taken.
  await add("office", "Prices");
  await expect(page.getByText("Another role has this name already.")).toBeVisible();
  await expect(page.getByRole("checkbox", { name: /^Prices/ })).toBeChecked();
  await page.getByLabel("Name of the role").fill("Pricing");
  await page.getByRole("button", { name: "Save" }).click();
  const pricing = page.getByRole("listitem").filter({ has: page.getByRole("heading", { name: "Pricing" }) });
  await expect(pricing.getByText("Costs and vehicles")).toBeVisible();
  await expect(pricing.getByText("Nobody has it")).toBeVisible();

  await page.getByRole("link", { name: "Members", exact: true }).first().click();
  const address = newAddress("jonas");
  await page.getByLabel("Email address").fill(address);
  await page.getByRole("radio", { name: /^Office/ }).check();
  await page.getByRole("button", { name: "Send invitation" }).click();
  await expect(page.getByText(`The invitation to ${address} is on its way.`)).toBeVisible();

  const jonas = await newPerson("Jonas Petersen", address);
  const other = await browser.newContext({ baseURL });
  await other.addCookies([{ name: "chargeweave_session", value: jonas, url: baseURL! }]);
  const theirs = await other.newPage();
  await theirs.goto(await linkFromMail(address, "invitation"));
  await theirs.getByRole("button", { name: "Accept the invitation" }).click();
  await expect(theirs.getByRole("link", { name: "Tickets", exact: true })).toBeVisible();
  await expect(theirs.getByRole("link", { name: "Price lists" })).toBeHidden();
  await theirs.goto(`/en/organisations/${id}/price-lists`);
  await expect(theirs.getByRole("heading", { level: 1 })).not.toHaveText("Price lists");

  // They manage members, but not the owner, and give only what they have.
  await theirs.goto(`/en/organisations/${id}/members`);
  await expect(theirs.getByLabel("Role of Jonas Petersen")).toBeVisible();
  await expect(theirs.getByLabel("Role of Mira Kowalski")).toBeHidden();
  await expect(theirs.getByRole("radio")).toHaveCount(1);
  await expect(theirs.getByRole("radio")).toBeChecked();
  await theirs.goto(`/en/organisations/${id}/members/roles/new`);
  await expect(theirs.getByRole("checkbox")).toHaveCount(2);
  await other.close();

  // A change counts at once. A role that somebody has can't be deleted.
  await page.goto(`/en/organisations/${id}/members/roles`);
  await page.getByRole("link", { name: "Change role: Office" }).click();
  await page.getByRole("button", { name: "Delete role" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: "Delete role" }).click();
  await expect(dialog.getByText("A member, an open invitation or an API key has this role.")).toBeVisible();
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await page.getByRole("checkbox", { name: /^Members and roles/ }).uncheck();
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByRole("heading", { name: "Roles", exact: true })).toBeVisible();
  await page.goto(`/en/organisations/${id}/members`);
  await page.getByLabel("Role of Jonas Petersen").selectOption("Pricing");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Saved")).toBeVisible();
  await page.goto(`/en/organisations/${id}/history`);
  await expect(page.getByText(/changed the role of .* from Office to Pricing/)).toBeVisible();
  await expect(page.getByText("changed what the role Office allows. Before: Members and roles, Tickets and alarms. Now: Tickets and alarms")).toBeVisible();
});
