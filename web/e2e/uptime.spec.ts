import { expect, test } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { Charger } from "./charger";
import { call, newAddress, newPerson } from "./people";

test("what a station reports shows up in its uptime, and maintenance is planned ahead", async ({ page, baseURL }) => {
  test.slow();
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Harbour", address: "Kiel" }, token);
  const { password } = await call<{ password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Quay 1", identity: "CW-1" }, token);
  const charger = await Charger.connect(id, "CW-1", password);
  await charger.status(1, "Available");
  await charger.status(2, "Faulted", "GroundFailure");
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);

  await page.goto(`/en/organisations/${id}/stations`);
  await page.getByRole("link", { name: "Uptime" }).click();
  await expect(page.getByText("2 charging points")).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "What was reported as CSV" }).click();
  const file = await readFile(await (await download).path(), "utf8");
  expect(file.trim().split("\r\n")).toHaveLength(2);
  expect(file).toContain("Harbour,Quay 1,2,1,faulted,");
  await page.getByRole("link", { name: "Harbour" }).click();
  await page.getByRole("row", { name: /Charging point 2/ }).getByRole("link", { name: "Quay 1" }).click();
  await expect(page.getByText("Charging point 2, connector 1")).toBeVisible();

  await page.getByRole("link", { name: "Plan maintenance" }).click();
  await expect(page.getByLabel("Where")).toHaveValue(/^station:/);
  const plan = page.getByRole("button", { name: "Plan maintenance" });
  await page.getByLabel("What is done").fill("New cable");
  await page.getByLabel("Begins").fill("2020-01-01T10:00");
  await page.getByLabel("Ends").fill("2099-01-01T10:00");
  await plan.click();
  await expect(page.getByText(/only be planned ahead\. Choose/)).toBeVisible();
  // What was typed is still there.
  await expect(page.getByLabel("What is done")).toHaveValue("New cable");
  await page.getByLabel("Begins").fill("");
  await plan.click();

  const planned = page.getByRole("listitem").filter({ hasText: "New cable" });
  await expect(planned.getByText("Quay 1, Harbour", { exact: true })).toBeVisible();
  await planned.getByRole("button", { name: "End now: Quay 1, Harbour" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "End now" }).click();
  await expect(page.getByText("No maintenance is planned.")).toBeVisible();
  charger.close();
});
