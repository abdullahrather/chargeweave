import { expect, test } from "@playwright/test";
import { call, newAddress, newPerson } from "./people";

test("a program works with a key until it is deleted, and the history names it", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  await page.goto(`/en/organisations/${id}/settings`);
  await page.getByRole("link", { name: "Manage API keys" }).click();
  await expect(page.getByText("There are no keys yet.")).toBeVisible();

  const role = page.getByLabel("Role");
  await expect(role.getByRole("option", { name: "Owner" })).toHaveCount(0);
  await role.selectOption("Operator");
  await page.getByLabel("Valid for").selectOption("30 days");
  await page.getByRole("button", { name: "Make key" }).click();
  // The rest stays while the name is missing.
  await expect(page.getByRole("textbox", { name: "Name" })).toHaveAttribute("aria-invalid", "true");
  await expect(role).toHaveValue("operator");
  await expect(page.getByLabel("Valid for")).toHaveValue("30");
  await page.getByRole("textbox", { name: "Name" }).fill("Accounting");
  await page.getByRole("button", { name: "Make key" }).click();
  const key = await page.locator("code").filter({ hasText: /^cwk_[\w-]{40,}$/ }).innerText();
  const listed = page.getByRole("listitem").filter({ hasText: "Accounting" });
  await expect(listed.getByText("never used")).toBeVisible();

  await call("POST", `/organisations/${id}/sites`, { name: "Hafen West", address: "Kai 4, Kiel" }, key);
  await page.reload();
  await expect(listed.getByText("last used")).toBeVisible();
  // It was shown only once.
  await expect(page.getByText(key)).toHaveCount(0);

  await listed.getByRole("button", { name: "Delete: Accounting" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByText("There are no keys yet.")).toBeVisible();
  await expect(call("GET", `/organisations/${id}`, undefined, key)).rejects.toThrow("401");
  await page.goto(`/en/organisations/${id}/history`);
  await expect(page.getByText("Accounting (API key) added the site Hafen West")).toBeVisible();
  await expect(page.getByText(/Mira Kowalski deleted the API key Accounting \(cwk_....…\)/)).toBeVisible();
});
