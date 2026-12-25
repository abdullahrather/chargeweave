import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import { call, newAddress, newPerson } from "./people";

test("an organisation gets a root for its cars, and gives it up", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Harbour", address: "Kiel" }, token);
  await call("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Quay 1", identity: "CW-1" }, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);

  await page.goto(`/en/organisations/${id}/stations`);
  await page.getByRole("link", { name: "Plug and Charge" }).click();
  await page.getByRole("button", { name: "Turn on" }).click();
  await expect(page.getByText("No station has been asked yet.")).toBeVisible();

  const waiting = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download the root" }).click();
  const download = await waiting;
  expect(download.suggestedFilename()).toBe("v2g-root.pem");
  const { root } = await call<{ root: { pem: string } }>("GET", `/organisations/${id}/plug-and-charge`, undefined, token);
  expect(await readFile(await download.path(), "utf8")).toBe(root.pem);

  await page.getByRole("button", { name: "Turn off" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Turn off" }).click();
  await expect(page.getByRole("button", { name: "Turn on" })).toBeVisible();
});
