import { expect, test } from "@playwright/test";
import { call, newAddress, newPerson } from "./people";
import { photo } from "./photo";

type Story = { id: string; photos: { width: number; height: number }[] };

test("photos of a ticket and of a step", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Harbour", address: "Kiel" }, token);
  const steps = [{ text: "The type plate", answer: "photo" }, { text: "Housing undamaged" }];
  const { id: checklist } = await call<{ id: string }>("POST", `/organisations/${id}/checklists`, { name: "Yearly check", steps }, token);
  const ticket = await call<Story>("POST", `/organisations/${id}/tickets`, { title: "Look", site_id: site.id, checklist_id: checklist }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  await page.goto(`/en/organisations/${id}/tickets/${ticket.id}`);

  // Larger than what is kept, so the browser makes it smaller first.
  const sent: number[] = [];
  page.on("request", (request) => request.method() === "PUT" && sent.push(request.postDataBuffer()?.length ?? 0));
  const large = { name: "one.png", mimeType: "image/png", buffer: photo(3000, 2000) };
  await page.getByLabel("Add photos: Look", { exact: true }).setInputFiles([large, { ...large, name: "two.png", buffer: photo(600, 800) }]);
  const list = page.getByRole("list", { name: "Photos: Look" });
  await expect(list.getByRole("button")).toHaveCount(2);
  const { photos } = await call<Story>("GET", `/organisations/${id}/tickets/${ticket.id}`, undefined, token);
  expect(photos).toMatchObject([
    { width: 2000, height: 1333 },
    { width: 600, height: 800 },
  ]);
  expect(sent).toHaveLength(2);
  for (const image of await list.locator("img").all()) await expect.poll(() => image.evaluate((one: HTMLImageElement) => one.naturalWidth)).toBeGreaterThan(0);

  await list.getByRole("button", { name: "Open photo 1: Look" }).click();
  const dialog = page.getByRole("dialog", { name: "Look" });
  await expect.poll(() => dialog.getByRole("img").evaluate((one: HTMLImageElement) => one.naturalWidth)).toBe(2000);
  await page.keyboard.press("ArrowRight");
  await expect.poll(() => dialog.getByRole("img").evaluate((one: HTMLImageElement) => one.naturalWidth)).toBe(600);
  await dialog.getByRole("button", { name: "Delete" }).click();
  await expect(dialog).toHaveCount(0);
  await expect(list.getByRole("button")).toHaveCount(1);
  await list.getByRole("button").click();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);

  await page.getByLabel("Add photos: Look", { exact: true }).setInputFiles({ name: "notes.png", mimeType: "image/png", buffer: Buffer.from("no photo at all") });
  await expect(page.getByText("This file isn't a photo that can be opened.")).toBeVisible();

  const checks = page.getByRole("region", { name: "Yearly check" });
  await expect(checks.getByText("0 of 2 answered")).toBeVisible();
  await checks.getByLabel("Add photos: The type plate").setInputFiles(large);
  await expect(checks.getByText("1 of 2 answered")).toBeVisible();
  // What is wrong can be shown too.
  await expect(checks.getByLabel("Add photos: Housing undamaged")).toHaveCount(0);
  await checks.getByRole("button", { name: "Not fine" }).click();
  await checks.getByLabel("Add photos: Housing undamaged").setInputFiles(large);
  await expect(checks.getByRole("list", { name: "Photos: Housing undamaged" }).getByRole("button")).toHaveCount(1);

  await page.getByLabel("State").selectOption("Done");
  await page.getByRole("button", { name: "Add to the ticket" }).click();
  await expect(page.getByText("State: Open → Done")).toBeVisible();
  await expect(page.locator("input[type=file]")).toHaveCount(0);
  await checks.getByRole("button", { name: "Open photo 1: The type plate" }).click();
  await expect(page.getByRole("dialog").getByRole("button", { name: "Delete" })).toHaveCount(0);
});

test("a photo that got no answer is sent again, once", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Harbour", address: "Kiel" }, token);
  const ticket = await call<Story>("POST", `/organisations/${id}/tickets`, { title: "Look", site_id: site.id }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  await page.goto(`/en/organisations/${id}/tickets/${ticket.id}`);
  const addresses: string[] = [];
  await page.route("**/photos/*", async (route) => {
    if (route.request().method() !== "PUT") return route.continue();
    addresses.push(route.request().url());
    if (addresses.length > 1) return route.continue();
    // It arrives, but the answer gets lost.
    await route.fetch();
    return route.abort("connectionreset");
  });
  await page.getByLabel("Add photos: Look").setInputFiles({ name: "one.png", mimeType: "image/png", buffer: photo(60, 40) });
  await expect(page.getByRole("list", { name: "Photos: Look" }).getByRole("button")).toHaveCount(1);
  expect(addresses).toHaveLength(2);
  expect(new Set(addresses).size).toBe(1);
});
