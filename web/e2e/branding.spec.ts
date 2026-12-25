import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { Charger } from "./charger";
import { call, newAddress, newPerson } from "./people";
import { photo } from "./photo";

test("guests see the organisation's logo and colour", async ({ page, browser, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Hafen West", address: "Kai 4, Kiel" }, token);
  const station = await call<{ id: string; password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Einfahrt", identity: "CW-1" }, token);
  const { guest_code: code } = await call<{ guest_code: string }>("GET", `/organisations/${id}/stations/${station.id}`, undefined, token);
  const charger = await Charger.connect(id, "CW-1", station.password);
  await charger.status(1, "Available");

  // Without a look of its own, its name is there.
  await page.goto(`/en/charge/${code}/1`);
  const header = page.locator("header:visible");
  await expect(header).toHaveText(/^Nordlicht Laden/);
  await expect(header).toHaveCount(1);
  await expect(page).toHaveTitle("Hafen West, Einfahrt · Nordlicht Laden");

  const office = await (await browser.newContext({ baseURL })).newPage();
  await office.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  await office.goto(`/en/organisations/${id}/settings`);
  await office.getByRole("link", { name: "Change the look" }).click();
  await office.getByLabel("Colour", { exact: true }).fill("green");
  await office.getByRole("button", { name: "Save" }).click();
  await expect(office.locator("[aria-invalid=true]")).toHaveCount(1);
  await office.getByLabel("Colour", { exact: true }).fill("#C8F31D");
  await office.getByRole("button", { name: "Save" }).click();
  await expect(office.getByRole("button", { name: "Use the usual colours" })).toBeVisible();
  const example = office.getByText("Pay", { exact: true }).first();
  await expect(example).toHaveCSS("background-color", "rgb(200, 243, 29)");
  await expect(example).toHaveCSS("color", "rgb(0, 0, 0)");

  await office.getByLabel("Logo").setInputFiles({ name: "logo.png", mimeType: "image/png", buffer: Buffer.from("not a picture") });
  await office.getByRole("button", { name: "Use this logo" }).click();
  await expect(office.getByText("This file isn't a picture that can be opened.")).toBeVisible();
  await office.getByLabel("Logo").setInputFiles({ name: "logo.jpg", mimeType: "image/jpeg", buffer: photo(3000, 600) });
  await office.getByRole("button", { name: "Use this logo" }).click();
  await expect(office.getByRole("img", { name: "Nordlicht Laden" })).toHaveCount(2);

  for (const colorScheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme });
    await page.goto(`/en/charge/${code}/1`);
    const logo = header.getByRole("img", { name: "Nordlicht Laden" });
    await expect(logo).toBeVisible();
    await expect.poll(() => logo.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBe(800);
    const { violations } = await new AxeBuilder({ page }).analyze();
    expect(violations.map(({ id }) => id)).toEqual([]);
  }
  // Only there: the rest of the website stays as it is.
  await page.goto("/en/map");
  await expect(header).toHaveText(/^Chargeweave/);

  await office.getByRole("button", { name: "Remove the logo" }).click();
  await expect(office.getByRole("img", { name: "Nordlicht Laden" })).toHaveCount(0);
  await office.getByRole("button", { name: "Use the usual colours" }).click();
  await expect(office.getByRole("button", { name: "Use the usual colours" })).toHaveCount(0);
  await office.context().close();
  await charger.close();
});
