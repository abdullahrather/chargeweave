import { expect, test } from "@playwright/test";
import { Charger } from "./charger";
import { call, newAddress, newPerson } from "./people";

test("the stations of a site are put on its plan", async ({ page, baseURL }) => {
  const token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name: "Depot Süd", address: "Kiel" }, token);
  const add = (name: string, identity: string) =>
    call<{ id: string; password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name, identity }, token);
  const first = await add("Bay 1", "CW-1");
  await add("Bay 2", "CW-2");
  await add("Gate", "CW-3");
  await page.context().addCookies([{ name: "chargeweave_session", value: token, url: baseURL! }]);
  const main = page.getByRole("main");

  await page.goto(`/en/organisations/${id}/stations`);
  await main.getByRole("link", { name: "Site plan: Depot Süd" }).click();
  await expect(main.getByText("Nobody has arranged the stations of this site yet.")).toBeVisible();
  await main.getByRole("link", { name: "Arrange the stations" }).click();
  const board = main.getByRole("group", { name: "Plan, 6 by 4 squares" });
  const tile = (name: string) => main.getByRole("button", { name: new RegExp(`^${name}`) });
  const said = main.getByRole("status");
  /** The middle of a square. */
  const square = async (column: number, row: number) => {
    const box = (await board.boundingBox())!;
    return { x: box.x + ((column - 0.5) * box.width) / 6, y: box.y + ((row - 0.5) * box.height) / 4 };
  };

  // Dragged.
  await tile("Bay 1").hover();
  await page.mouse.down();
  const there = await square(3, 2);
  await page.mouse.move(there.x, there.y, { steps: 5 });
  await page.mouse.up();
  await expect(said).toHaveText("Bay 1: column 3, row 2");

  // Chosen, and then a square.
  await tile("Bay 2").click();
  await expect(said).toHaveText("Bay 2 is chosen. Now choose a square.");
  const next = await square(1, 1);
  await page.mouse.click(next.x, next.y);
  await expect(said).toHaveText("Bay 2: column 1, row 1");

  // With the keyboard: onto the first free square, and on from there.
  await tile("Gate").focus();
  await page.keyboard.press("Enter");
  await expect(said).toHaveText("Gate: column 2, row 1");
  await expect(tile("Gate")).toBeFocused();
  await page.keyboard.press("ArrowRight");
  await expect(said).toHaveText("Gate: column 3, row 1");
  // They change places.
  await page.keyboard.press("ArrowDown");
  await expect(said).toHaveText("Gate: column 3, row 2");
  await expect(tile("Bay 1")).toHaveText("Bay 1, 3/1");
  await page.keyboard.press("Delete");
  await expect(said).toHaveText("Gate is off the plan.");
  await expect(tile("Gate")).toBeFocused();

  // On a phone only the plan scrolls sideways, not the page.
  await page.setViewportSize({ width: 360, height: 800 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(360);

  await main.getByRole("button", { name: "Save the plan" }).click();
  await expect(main.getByRole("link", { name: "Arrange the stations" })).toBeVisible();
  const plan = main.getByRole("region", { name: "Site plan" });
  await expect(plan.getByRole("link")).toHaveText([/^Bay 2/, /^Bay 1/]);
  await expect(plan.getByRole("link", { name: "Gate" })).toHaveCount(0);
  await expect(main.getByRole("link", { name: /^Gate/ })).toBeVisible();

  // It is live.
  const charger = await Charger.connect(id, "CW-1", first.password);
  await charger.status(1, "Available");
  await expect(plan.getByRole("link", { name: "Bay 1" })).toContainText("Free");
  await plan.getByRole("link", { name: "Bay 1" }).click();
  await expect(main.getByRole("heading", { name: "Bay 1", level: 1 })).toBeVisible();
});
