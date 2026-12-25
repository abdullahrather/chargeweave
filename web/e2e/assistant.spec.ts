import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { Charger } from "./charger";
import { call, newAddress, newPerson } from "./people";

// The answers are those of pretend-model.ts.

let token: string;
let id: string;
let password: string;

test.beforeEach(async ({ context, baseURL }) => {
  token = await newPerson("Mira Kowalski", newAddress("mira"));
  id = (await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token)).id;
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Hafen", address: "Kiel" }, token);
  password = (await call<{ password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Quay 1", identity: "CW-1" }, token)).password;
  await context.addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
});

async function accessible(page: Page) {
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations.map(({ id, nodes }) => `${id}: ${nodes.map((node) => node.html).join(" ")}`)).toEqual([]);
  const [content, screen] = await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
  expect(content, "nothing is wider than the screen").toBeLessThanOrEqual(screen);
}

test("questions about the network", async ({ page }) => {
  const main = page.getByRole("main");
  const tab = page.getByRole("navigation", { name: "Organisation" }).getByRole("link", { name: "Assistant" });
  await page.goto(`/en/organisations/${id}/settings`);
  await expect(main.getByText("would go to pretend-model (pretend)")).toBeVisible();
  await expect(tab).toHaveCount(0);
  await main.getByRole("button", { name: "Turn the assistant on" }).click();
  await expect(main.getByRole("button", { name: "Turn the assistant off" })).toBeVisible();
  await tab.click();

  await main.getByRole("button", { name: "Which site used the most energy in the last 30 days?" }).click();
  await expect(page).toHaveURL(/\/assistant\/[\da-f-]{36}$/);
  await expect(main.getByRole("cell", { name: "Hafen" })).toBeVisible();
  // What the model writes can't lead anywhere or load anything. Only the sources are links.
  await expect(main.getByText("Read more here")).toBeVisible();
  await expect(main.getByRole("link", { name: "more here" })).toHaveCount(0);
  await expect(main.locator("img")).toHaveCount(0);

  const question = main.getByRole("textbox", { name: "Your question" });
  await question.fill("And how many\nstations?");
  await question.press("Enter");
  await expect(main.getByRole("heading", { name: "And how many stations?" })).toBeVisible();
  await expect(main.getByRole("table")).toHaveCount(2);
  await expect(main.getByRole("button", { name: "Ask", exact: true })).toBeEnabled();

  // One that isn't answered leaves nothing behind, and can be asked again.
  await question.fill("Something forbidden");
  await question.press("Enter");
  await expect(main.getByText("The AI model doesn't want to answer that.")).toBeVisible();
  await question.fill("An endless story");
  await question.press("Enter");
  await expect(main.getByRole("table")).toHaveCount(3);
  await main.getByRole("button", { name: "Stop" }).click();
  await expect(question).toHaveValue("An endless story");
  await page.reload();
  await expect(main.getByRole("table")).toHaveCount(2);

  await main.getByRole("link", { name: "Sites", exact: true }).first().click();
  await expect(page).toHaveURL(/\/stations$/);
  await page.goBack();
  await main.getByRole("button", { name: "Delete this conversation" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete this conversation" }).click();
  await expect(page).toHaveURL(/\/assistant$/);
  await expect(main.getByText("For example")).toBeVisible();
  await expect(main.getByRole("navigation", { name: "Your conversations" })).toHaveCount(0);
});

test("why something is wrong, and a ticket for it", async ({ page }) => {
  test.setTimeout(90_000);
  await call("PUT", `/organisations/${id}/assistant`, { on: true }, token);
  const rules = { offline_minutes: null, fault_minutes: 0, unused_days: null, at_risk_minutes: null, email_minutes: null };
  await call("PUT", `/organisations/${id}/alarm-settings`, rules, token);
  const charger = await Charger.connect(id, "CW-1", password);
  await charger.status(1, "Faulted", "HighTemperature");

  const main = page.getByRole("main");
  await page.goto(`/en/organisations/${id}/alarms`);
  // The server looks for alarms every 15 seconds.
  await main.getByRole("link", { name: "Find out why: Quay 1" }).click({ timeout: 40_000 });
  await expect(main.getByRole("heading", { name: "Quay 1", level: 1 })).toBeVisible();
  await main.getByRole("button", { name: "Find out why" }).click();
  await expect(main.getByRole("article").getByText("The plug became too hot.")).toBeVisible();
  await main.getByText("Messages that show it (1)").click();
  await expect(main.getByRole("region", { name: "StatusNotification" })).toContainText("HighTemperature");
  await expect(main.getByRole("link", { name: "Messages of a station: Quay 1" })).toBeVisible();
  await accessible(page);
  await page.setViewportSize({ width: 360, height: 740 });
  await accessible(page);

  // The person can change the draft before it becomes a ticket.
  await main.getByRole("link", { name: "Make this ticket" }).click();
  await expect(main.getByLabel("What is to be done?")).toHaveValue("Check the plug for heat damage");
  await expect(main.getByLabel("Priority")).toHaveValue("high");
  await main.getByLabel("Details").fill("Take two spare cables along.");
  await main.getByRole("button", { name: "Make the ticket" }).click();
  await expect(main.getByRole("heading", { name: "Check the plug for heat damage", level: 1 })).toBeVisible();
  await expect(main.getByRole("paragraph").filter({ hasText: "Take two spare cables along." })).toBeVisible();
  // What was found out about the alarm is there too.
  await expect(main.getByRole("article").getByText("The plug became too hot.")).toBeVisible();
  await main.getByRole("button", { name: "Look again" }).click();
  await expect(main.getByText("Earlier reports (1)")).toBeVisible();
  charger.close();
});
