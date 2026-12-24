import { expect, test } from "@playwright/test";
import { call, newAddress, newPerson } from "./people";

test("spare parts arrive, move to a van, and are used on a ticket", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Harbour", address: "Kiel" }, token);
  const ticket = await call<{ id: string }>("POST", `/organisations/${id}/tickets`, { title: "Cable is torn", site_id: site.id }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);

  await page.goto(`/en/organisations/${id}/tickets`);
  await page.getByRole("link", { name: "Spare parts" }).click();
  for (const place of ["Store", "Van 1"]) {
    await page.getByLabel("Name of the place").last().fill(place);
    await page.getByRole("button", { name: "Add the place" }).click();
    await expect(page.getByRole("listitem").filter({ hasText: place })).toBeVisible();
    await expect(page.getByLabel("Name of the place").last()).toHaveValue("");
  }
  await page.getByRole("link", { name: "New spare part" }).click();
  await page.getByLabel("Name of the part").fill("Cable, 5 m");
  await page.getByLabel("Manufacturer's number").fill("AB-7");
  await page.getByLabel("Running out with").fill("few");
  await page.getByRole("button", { name: "Save the part" }).click();
  await expect(page.getByText("This doesn't look right.")).toBeVisible();
  await page.getByLabel("Running out with").fill("2");
  await page.getByRole("button", { name: "Save the part" }).click();
  await expect(page.getByRole("heading", { name: "Cable, 5 m" })).toBeVisible();
  await expect(page.getByText("Running out", { exact: true })).toBeVisible();

  const save = page.getByRole("button", { name: "Save", exact: true });
  await page.getByLabel("How many").fill("4");
  await save.click();
  await expect(page.getByText("4 arrived at Store")).toBeVisible();
  await expect(page.getByText("Running out", { exact: true })).toHaveCount(0);
  await page.getByLabel("What", { exact: true }).selectOption("Moved");
  await page.getByLabel("How many").fill("5");
  await save.click();
  await expect(page.getByText("There aren't that many there. Count again if there are.")).toBeVisible();
  await expect(page.getByLabel("What", { exact: true })).toHaveValue("moved");
  await page.getByLabel("How many").fill("1");
  await save.click();
  await expect(page.getByText("1 moved from Store to Van 1")).toBeVisible();

  await page.goto(`/en/organisations/${id}/tickets/${ticket.id}`);
  await page.getByLabel("Taken from").selectOption("Van 1");
  await page.getByLabel("How many").fill("2");
  await page.getByRole("button", { name: "Add the part" }).click();
  await expect(page.getByText("2 from Van 1 · Mira Kowalski")).toBeVisible();
  await expect(page.getByLabel("Taken from")).toHaveValue(/.+/);

  // One more than there should have been.
  await page.goto(`/en/organisations/${id}/tickets/parts`);
  await expect(page.getByText(/Van 1: -1/)).toBeVisible();
  await expect(page.getByText("More were used than there should have been. Count again.")).toBeVisible();
  await page.getByRole("link", { name: "Cable, 5 m" }).click();
  await page.getByRole("link", { name: "Ticket #1" }).click();
  await page.getByRole("button", { name: "Put back: Cable, 5 m" }).click();
  await expect(page.getByText("2 from Van 1 · Mira Kowalski")).toHaveCount(0);

  await page.goto(`/en/organisations/${id}/tickets/parts`);
  await expect(page.getByText("Store: 3 · Van 1: 1")).toBeVisible();
  await page.getByText("Van 1", { exact: true }).click();
  await page.getByRole("button", { name: "Delete: Van 1" }).click();
  await expect(page.getByText("There are still parts. Move or remove them first.")).toBeVisible();
});
