import { expect, test } from "@playwright/test";
import { Charger } from "./charger";
import { call, newAddress, newPerson } from "./people";

test("a new firmware reaches a station, at the second try", async ({ page, baseURL }) => {
  test.slow();
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Harbour", address: "Kiel" }, token);
  const station = await call<{ password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Quay 1", identity: "CW-1" }, token);
  const charger = await Charger.connect(id, "CW-1", station.password);
  await charger.status(1, "Available");
  const asked: unknown[] = [];
  charger.answer = (action, payload) => {
    if (action !== "UpdateFirmware") return { status: "Accepted" };
    asked.push(payload.location);
    return {};
  };
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);

  await page.goto(`/en/organisations/${id}/stations`);
  await page.getByRole("link", { name: "Firmware", exact: true }).click();
  await expect(page.getByText("2.4.1")).toBeVisible();
  await page.getByRole("link", { name: "New firmware: Duo 22" }).click();
  await page.getByLabel("New version").fill("2.5.0");
  await page.getByLabel("Address of the file").fill("https://someone:secret@firmware.invalid/duo.bin");
  await page.getByLabel("Waves, in percent").fill("50, 10");
  await page.getByLabel("Pause after this many failures").fill("1");
  const start = page.getByRole("button", { name: "Start the update" });
  await start.click();
  await expect(page.getByLabel("Waves, in percent")).toHaveAccessibleDescription(/This doesn't look right/);
  await page.getByLabel("Waves, in percent").fill("50, 100");
  await start.click();
  await expect(page.getByLabel("Address of the file")).toHaveAccessibleDescription(/This doesn't look right/);
  await page.getByLabel("Address of the file").fill("https://firmware.invalid/duo.bin");
  await start.click();

  await expect(page.getByRole("heading", { name: "Firmware 2.5.0 for Duo 22" })).toBeVisible();
  await expect.poll(() => asked, { timeout: 30_000 }).toEqual(["https://firmware.invalid/duo.bin"]);
  await charger.call("FirmwareStatusNotification", { status: "DownloadFailed" });
  await expect(page.getByText("The station couldn't download the file.")).toBeVisible();
  await expect(page.getByText("Finished")).toBeVisible({ timeout: 30_000 });

  await page.getByRole("button", { name: "Try those that failed again" }).click();
  await expect(page.getByText("Finished")).toHaveCount(0);
  await expect.poll(() => asked.length, { timeout: 30_000 }).toBe(2);
  await charger.call("FirmwareStatusNotification", { status: "Installing" });
  await expect(page.getByText("Installing").last()).toBeVisible();
  await charger.call("BootNotification", { chargePointVendor: "Voltavia", chargePointModel: "Duo 22", firmwareVersion: "2.5.0" });
  await expect(page.getByText("1 of 1 stations have it")).toBeVisible();
  await expect(page.getByText("Finished")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("button", { name: "Pause" })).toHaveCount(0);
  charger.close();
});

test("an update can be paused, go on, and be stopped", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Harbour", address: "Kiel" }, token);
  const station = await call<{ password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Quay 1", identity: "CW-1" }, token);
  // Once it isn't connected any more, it never has its turn.
  (await Charger.connect(id, "CW-1", station.password)).close();
  const body = { vendor: "Voltavia", model: "Duo 22", version: "2.5.0", address: "https://firmware.invalid/duo.bin" };
  const campaign = await call<{ id: string }>("POST", `/organisations/${id}/firmware-campaigns`, body, token);
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);

  await page.goto(`/en/organisations/${id}/stations/firmware`);
  await page.getByRole("link", { name: "See how far it is: Duo 22" }).click();
  await expect(page).toHaveURL(new RegExp(`${campaign.id}$`));
  await page.getByRole("button", { name: "Pause" }).click();
  await page.getByRole("button", { name: "Go on" }).click();
  await expect(page.getByRole("button", { name: "Pause" })).toBeVisible();
  await page.getByRole("button", { name: "Stop for good" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Stop for good" }).click();
  await expect(page.getByText("Left out").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Go on" })).toHaveCount(0);
});
