import { expect, test } from "@playwright/test";
import { Charger } from "./charger";
import { call, newAddress, newPerson } from "./people";

test("settings that are different are shown, and set back on request", async ({ page, baseURL }) => {
  test.slow();
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Harbour", address: "Kiel" }, token);
  const values: Record<string, Record<string, string>> = { "CW-1": { HeartbeatInterval: "300" }, "CW-2": { HeartbeatInterval: "900" }, "CW-3": { HeartbeatInterval: "900" } };
  const chargers = [];
  let refuses = true;
  for (const [at, [identity, settings]] of Object.entries(values).entries()) {
    const { password } = await call<{ password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: `Quay ${at + 1}`, identity }, token);
    const charger = await Charger.connect(id, identity, password);
    charger.answer = (action, payload) => {
      if (action === "GetConfiguration") {
        const asked = payload.key as string[];
        return {
          configurationKey: asked.filter((key) => key in settings).map((key) => ({ key, readonly: false, value: settings[key] })),
          unknownKey: asked.filter((key) => !(key in settings)),
        };
      }
      if (action !== "ChangeConfiguration") return { status: "Accepted" };
      if (identity === "CW-2" && refuses) return { status: "Rejected" };
      settings[payload.key as string] = payload.value as string;
      return { status: "Accepted" };
    };
    chargers.push(charger);
  }
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);

  await page.goto(`/en/organisations/${id}/stations`);
  await page.getByRole("link", { name: "Station settings" }).click();
  await page.getByRole("link", { name: "Set up: Duo 22" }).click();
  await page.getByLabel("Name, setting 1").fill("AuthorizationKey");
  await page.getByLabel("Value, setting 1").fill("300");
  const save = page.getByRole("button", { name: "Save the list" });
  await save.click();
  await expect(page.getByText(/Passwords can't be on the list/)).toBeVisible();
  await page.getByLabel("Name, setting 1").fill("HeartbeatInterval");
  await page.getByRole("button", { name: "Add a setting" }).click();
  await page.getByLabel("Name, setting 2").fill("LightIntensity");
  await page.getByLabel("Value, setting 2").fill("50");
  await save.click();

  await expect(page.getByText("2 different")).toBeVisible();
  await expect(page.getByText("3 without this setting")).toBeVisible();
  await expect(page.getByText("Instead: 900 (2×)")).toBeVisible();
  const two = page.getByRole("listitem").filter({ hasText: "Quay 2" });
  await two.getByRole("button", { name: "Set back: Quay 2" }).click();
  await expect(two.getByText("The station refused (Rejected)")).toBeVisible();

  refuses = false;
  await page.getByRole("button", { name: "Set all back" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Set all back" }).click();
  await expect(page.getByText("All stations are as they should be.")).toBeVisible();
  await expect(page.getByText("3 as it should be")).toBeVisible();
  expect(values["CW-2"].HeartbeatInterval).toBe("300");

  await page.getByRole("link", { name: "Change the list" }).click();
  await page.getByRole("button", { name: "Remove, setting 2" }).click();
  await save.click();
  await expect(page.getByText("LightIntensity")).toHaveCount(0);
  chargers.forEach((charger) => charger.close());
});
