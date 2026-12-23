import type { BrowserContext } from "@playwright/test";

/** An empty background for maps, so that the checks neither need nor bother the server it comes from. */
export async function emptyMap(context: BrowserContext) {
  await context.route("https://tiles.openfreemap.org/**", (route) =>
    route.fulfill({
      headers: { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*" },
      json: { version: 8, sources: {}, layers: [{ id: "background", type: "background", paint: { "background-color": "#dde3ee" } }] },
    }),
  );
}
