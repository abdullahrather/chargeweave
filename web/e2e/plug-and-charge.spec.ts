import { createPrivateKey, X509Certificate } from "node:crypto";
import { readFile } from "node:fs/promises";
import AxeBuilder from "@axe-core/playwright";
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

  // A contract for a car, whose key is only shown once.
  await page.getByRole("link", { name: "To the cards" }).click();
  const form = page.locator("form").filter({ has: page.getByRole("button", { name: "Make the contract" }) });
  await form.getByRole("textbox", { name: "Label" }).fill("Van 7");
  await form.getByRole("button", { name: "Make the contract" }).click();
  await expect(page.getByRole("link", { name: "Download the key" })).toBeVisible();
  const [card] = await call<{ number: string }[]>("GET", `/organisations/${id}/cards`, undefined, token);
  const file = async (link: string) => {
    const coming = page.waitForEvent("download");
    await page.getByRole("link", { name: link, exact: true }).click();
    const got = await coming;
    return { name: got.suggestedFilename(), text: await readFile(await got.path(), "utf8") };
  };
  const key = await file("Download the key");
  expect(key.name).toBe(`${card.number}-key.pem`);
  expect(key.text).toContain("PRIVATE KEY");
  const certificate = await file("Download the contract");
  expect(certificate.name).toBe(`${card.number}.pem`);
  expect(new X509Certificate(certificate.text).checkPrivateKey(createPrivateKey(key.text))).toBe(true);
  await expect(page.getByText("Contract of a car")).toBeVisible();

  await page.reload();
  await expect(page.getByText("Contract of a car")).toBeVisible();
  await expect(page.getByRole("link", { name: "Download the key" })).toHaveCount(0);
  await page.getByRole("button", { name: "Renew: Van 7" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Renew" }).click();
  const renewed = await file("Download the key");
  expect(renewed.text).not.toBe(key.text);
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations).toEqual([]);

  await page.goto(`/en/organisations/${id}/stations/plug-and-charge`);
  await page.getByRole("button", { name: "Turn off" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Turn off" }).click();
  await expect(page.getByRole("button", { name: "Turn on" })).toBeVisible();
  expect(await call("GET", `/organisations/${id}/cards`, undefined, token)).toEqual([]);
});
