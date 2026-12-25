import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import { call, linkFromMail, newAddress, newPerson, password } from "./people";

test("somebody gets a copy of their data, and deletes their account", async ({ page, baseURL, context }) => {
  const address = newAddress("jonas");
  const token = await newPerson("Jonas Weber", address);
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  await context.addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  await page.goto("/en/account");
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Get a copy" }).click();
  const copy = JSON.parse(await readFile(await (await download).path(), "utf8"));
  expect(copy.account.email).toBe(address);
  expect(copy.organisations[0].name).toBe("Nordlicht Laden");

  const remove = async () => {
    await page.getByRole("button", { name: "Delete account" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Delete account" }).click();
  };
  await remove();
  await expect(page.getByRole("dialog").getByText("You are the only owner of an organisation.")).toBeVisible();
  await page.getByRole("dialog").getByRole("button", { name: "Cancel" }).click();

  const other = newAddress("mira");
  const mira = await newPerson("Mira Kowalski", other);
  await call("POST", `/organisations/${id}/invitations`, { email: other, role: "owner" }, token);
  const link = new URL(await linkFromMail(other, "invitation"), "http://web");
  await call("POST", "/invitations/accept", { token: link.searchParams.get("token") }, mira);
  await remove();
  await expect(page).toHaveURL(/\/en$/);
  await page.goto("/en/sign-in");
  await page.getByRole("textbox", { name: "Email" }).fill(address);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByText("The email address or password is wrong.")).toBeVisible();

  await context.addCookies([{ name: "chargeweave_session", value: mira, url: baseURL! }]);
  await page.goto(`/en/organisations/${id}/history`);
  await expect(page.getByText("A member deleted their account")).toBeVisible();
  await page.goto(`/en/organisations/${id}/settings`);
  const months = page.getByRole("combobox", { name: "Forget it after" });
  await expect(months).toHaveValue("24");
  await months.selectOption("6 months");
  const form = page.locator("form").filter({ has: months });
  await form.getByRole("button", { name: "Save" }).click();
  await expect(form.getByText("Saved.")).toBeVisible();
  await page.reload();
  await expect(months).toHaveValue("6");
});
