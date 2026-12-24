import { expect, test } from "@playwright/test";
import { call, newAddress, newPerson } from "./people";

test("a webhook is added, tried out, paused and deleted", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  await page.goto(`/en/organisations/${id}/settings`);
  await page.getByRole("link", { name: "Manage webhooks" }).click();
  await expect(page.getByText("There are no webhooks yet.")).toBeVisible();

  const address = page.getByRole("textbox", { name: "Address", exact: true });
  await address.fill("http://localhost/hook");
  await page.getByRole("button", { name: "Add webhook" }).click();
  await expect(address).toHaveAttribute("aria-invalid", "true");
  await expect(page.getByText("Choose at least one.")).toBeVisible();
  // Nobody may have the server ask at addresses inside its own network.
  await address.fill("https://localhost/hook");
  await page.getByRole("checkbox", { name: "a ticket is added" }).check();
  await page.getByRole("button", { name: "Add webhook" }).click();
  const secret = page.locator("code").filter({ hasText: /^whsec_/ });
  await expect(secret).toHaveText(/^whsec_[\w+/]{43}=$/);

  await page.getByRole("link", { name: "https://localhost/hook" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "localhost" })).toBeVisible();
  await expect(secret).toBeHidden();
  await expect(page.getByText("Nothing was sent yet.")).toBeVisible();
  await page.getByRole("button", { name: "Send a test" }).click();
  const message = page.getByRole("listitem").filter({ has: page.getByRole("button", { name: "Send again: Test" }) });
  await expect(message.getByText("the address can't be reached from the internet")).toBeVisible({ timeout: 20_000 });
  await expect(message.getByText("Waiting")).toBeVisible();
  await expect(page.getByText("Not answering")).toBeVisible();

  await page.getByRole("checkbox", { name: "a ticket is added" }).uncheck();
  await page.getByRole("checkbox", { name: "an alarm is raised" }).check();
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Saved.")).toBeVisible();
  await page.getByRole("button", { name: "Pause" }).click();
  await expect(page.getByText("What happens meanwhile isn't told later.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Send a test" })).toHaveCount(0);
  await page.getByRole("button", { name: "Go on" }).click();
  await expect(page.getByRole("button", { name: "Pause" })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: "an alarm is raised" })).toBeChecked();

  await page.getByRole("button", { name: "Delete", exact: true }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByText("There are no webhooks yet.")).toBeVisible();
  await page.goto(`/en/organisations/${id}/history`);
  await expect(page.getByText("Mira Kowalski changed the webhook to localhost (ticket.added). Now: localhost (alarm.raised)")).toBeVisible();
  await expect(page.getByText("Mira Kowalski deleted the webhook to localhost")).toBeVisible();
});
