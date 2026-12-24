import { expect, test } from "@playwright/test";
import { call, newAddress, newPerson } from "./people";

test("a checklist, and a ticket that is only done with all of its answers", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  await call("POST", `/organisations/${id}/sites`, { name: "Harbour", address: "Kiel" }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);

  await page.goto(`/en/organisations/${id}/tickets`);
  await page.getByRole("link", { name: "Checklists" }).click();
  await page.getByRole("link", { name: "New checklist" }).click();
  await page.getByRole("button", { name: "Save the checklist" }).click();
  await expect(page.getByText("The checklist needs a name, and each step needs a text.")).toBeVisible();
  await page.getByLabel("Name of the checklist").fill("Yearly check");
  await page.getByLabel("What is to be checked, step 1").fill("Insulation resistance");
  await page.getByLabel("Kind of answer, step 1").selectOption("Number");
  await page.getByLabel("Unit, step 1").fill("MΩ");
  await page.getByRole("button", { name: "Add a step" }).click();
  await expect(page.getByLabel("What is to be checked, step 2")).toBeFocused();
  await page.keyboard.type("Housing undamaged");
  await page.getByRole("button", { name: "Move step 2 up" }).click();
  await page.getByRole("button", { name: "Add a step" }).click();
  await page.keyboard.type("Anything else");
  await page.getByLabel("Kind of answer, step 3").selectOption("Text");
  await page.getByRole("checkbox").nth(2).uncheck();
  await page.getByRole("button", { name: "Save the checklist" }).click();
  await expect(page.getByRole("heading", { name: "Yearly check" })).toBeVisible();
  await expect(page.getByRole("listitem").filter({ has: page.getByRole("heading", { name: "Yearly check" }) }).getByRole("listitem")).toHaveText(["Housing undamaged", "Insulation resistance · MΩ", "Anything else · Text · optional"]);
  // The next one starts empty.
  await page.getByRole("link", { name: "New checklist" }).click();
  await expect(page.getByLabel("Name of the checklist")).toHaveValue("");

  await page.goto(`/en/organisations/${id}/tickets/new`);
  await page.getByLabel("What is to be done?").fill("Yearly check 2027");
  await page.getByLabel("Checklist").selectOption("Yearly check");
  await page.getByRole("button", { name: "Make the ticket" }).click();
  const list = page.getByRole("region", { name: "Yearly check" });
  await expect(list.getByText("0 of 3 answered")).toBeVisible();

  const housing = list.getByRole("group", { name: "Housing undamaged" });
  await housing.getByRole("button", { name: "Not fine" }).click();
  await expect(housing.getByRole("button", { name: "Not fine" })).toHaveAttribute("aria-pressed", "true");
  await expect(list.getByText("1 of 3 answered · Not fine: 1")).toBeVisible();
  await page.getByLabel("State").selectOption("Done");
  await page.getByRole("button", { name: "Add to the ticket" }).click();
  await expect(page.getByText("Some required steps of the checklist have no answer yet.")).toBeVisible();

  const reading = list.getByLabel("Insulation resistance", { exact: true });
  await reading.fill("a lot");
  await list.getByRole("button", { name: "Save: Insulation resistance" }).click();
  await expect(list.getByText("This doesn't look right.")).toBeVisible();
  await expect(reading).toHaveValue("a lot");
  await reading.fill("230.5");
  await list.getByRole("button", { name: "Save: Insulation resistance" }).click();
  await expect(list.getByText("2 of 3 answered")).toBeVisible();
  await expect(reading).toHaveValue("230.5");
  // Pressed once more, an answer is taken back.
  await housing.getByRole("button", { name: "Not fine" }).click();
  await expect(list.getByText("1 of 3 answered")).toBeVisible();
  await housing.getByRole("button", { name: "Fine", exact: true }).click();
  await expect(list.getByText("2 of 3 answered")).toBeVisible();

  await page.getByLabel("State").selectOption("Done");
  await page.getByRole("button", { name: "Add to the ticket" }).click();
  await expect(page.getByText("State: Open → Done")).toBeVisible();
  // Then it stays as it is.
  await expect(list.getByRole("button")).toHaveCount(0);
  await expect(list.getByText("230.5 MΩ")).toBeVisible();
  await expect(list.getByText("No answer")).toBeVisible();
});

test("a ticket gets a checklist later, and loses it again", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Harbour", address: "Kiel" }, token);
  const { id: checklist } = await call<{ id: string }>("POST", `/organisations/${id}/checklists`, { name: "Short check", steps: [{ text: "Look at it" }] }, token);
  const ticket = await call<{ id: string }>("POST", `/organisations/${id}/tickets`, { title: "Look", site_id: site.id }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);

  await page.goto(`/en/organisations/${id}/tickets/${ticket.id}`);
  await page.getByRole("button", { name: "Add", exact: true }).click();
  await expect(page.getByRole("region", { name: "Short check" })).toBeVisible();
  await expect(page.getByText("Added the checklist Short check")).toBeVisible();
  await page.getByRole("button", { name: "Take this checklist off" }).click();
  await expect(page.getByText("Took off the checklist Short check")).toBeVisible();
  await expect(page.getByRole("region", { name: "Short check" })).toHaveCount(0);

  await page.goto(`/en/organisations/${id}/tickets/checklists/${checklist}`);
  await page.getByRole("button", { name: "Delete the checklist" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete the checklist" }).click();
  await expect(page.getByText("There are no checklists yet.")).toBeVisible();
});
