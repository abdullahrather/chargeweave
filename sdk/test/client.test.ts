import assert from "node:assert/strict";
import { test } from "node:test";
import { chargeweave, ChargeweaveError, type Input, type Output } from "../src/index.ts";

const organisationId = "01900000-0000-7000-8000-000000000001";

/** A server that gives one answer and remembers what it was asked. */
function server(status: number, body: BodyInit | null, type = "application/json") {
  const asked: Request[] = [];
  const pretend: typeof fetch = async (url, request) => {
    asked.push(new Request(url, request));
    return new Response(body, { status, headers: body === null ? {} : { "Content-Type": type } });
  };
  return { asked, api: chargeweave({ url: "https://api.example.com/base/", key: "cwk_x", organisationId, fetch: pretend }) };
}

test("asks for a list", async () => {
  const { api, asked } = server(200, "[]");
  const stations = await api.listStations({ query: { site_id: ["a", "b"] } });
  // Checked by the compiler: the answer has the type of the contract.
  const names: string[] = stations.map((one) => one.name);
  assert.deepEqual(names, []);
  assert.equal(asked[0]?.url, `https://api.example.com/base/organisations/${organisationId}/stations?site_id=a&site_id=b`);
  assert.equal(asked[0]?.headers.get("Authorization"), "Bearer cwk_x");
  await api.listStations();
  assert.equal(asked[1]?.url, `https://api.example.com/base/organisations/${organisationId}/stations`);
});

test("sends what is to be made", async () => {
  const { api, asked } = server(201, '{"id":"1"}');
  await api.createSite({ body: { name: "Harbour", address: "Kiel" } });
  assert.equal(asked[0]?.method, "POST");
  assert.equal(asked[0]?.headers.get("Content-Type"), "application/json");
  assert.deepEqual(await asked[0]?.json(), { name: "Harbour", address: "Kiel" });
});

test("sends a photo as it is, and reads files", async () => {
  const photo = new Blob(["x"], { type: "image/png" });
  const { api, asked } = server(200, "%PDF", "application/pdf");
  await api.addPhoto({ path: { ticket_id: "t", photo_id: "p" }, body: photo });
  assert.equal(asked[0]?.headers.get("Content-Type"), "image/png");
  const pdf: Blob = await api.getInvoice({ path: { invoice_id: "i" } });
  assert.equal(await pdf.text(), "%PDF");
});

test("answers nothing where there is nothing", async () => {
  const { api } = server(204, null);
  assert.equal(await api.deleteApiKey({ path: { key_id: "k" } }), undefined);
});

test("leaves following changes to the program", async () => {
  const { api } = server(200, "data: x\n\n", "text/event-stream");
  const answer: Response = await api.followChanges();
  assert.equal(await answer.text(), "data: x\n\n");
});

test("says why the API refused", async () => {
  const { api } = server(422, '{"code":"invalid","message":"Some fields…","fields":{"name":"required"}}');
  await assert.rejects(api.createSite({ body: { name: "", address: "" } }), (error) => {
    assert(error instanceof ChargeweaveError);
    assert.deepEqual([error.status, error.code, error.fields], [422, "invalid", { name: "required" }]);
    return true;
  });
  const between = server(502, "<html>", "text/html");
  await assert.rejects(between.api.listSites(), { status: 502, code: "unknown" });
});

test("a path can't lead somewhere else", async () => {
  const { api, asked } = server(200, "{}");
  await api.getStation({ path: { station_id: "../x?y" } });
  assert.equal(new URL(asked[0]?.url ?? "").pathname, `/base/organisations/${organisationId}/stations/..%2Fx%3Fy`);
  await assert.rejects(chargeweave({ url: "https://api.example.com" }).listSites(), /organisation_id is missing/);
});

test("a strange address takes no longer than others", async () => {
  const pretend: typeof fetch = async () => Response.json([]);
  const begun = performance.now();
  await chargeweave({ url: `https://api.example.com${"/".repeat(100_000)}x`, organisationId, fetch: pretend }).listSites();
  assert.ok(performance.now() - begun < 1000);
});

test("the types know what is needed", () => {
  const site: Input<"createSite"> = { body: { name: "Harbour", address: "Kiel" } };
  // @ts-expect-error A site needs an address.
  const incomplete: Input<"createSite"> = { body: { name: "Harbour" } };
  // @ts-expect-error A station is needed.
  const nowhere: Input<"getStation"> = {};
  const nothing: Output<"deleteApiKey"> = undefined;
  assert.ok([site, incomplete, nowhere, nothing]);
});

test("the built package can be loaded", async () => {
  const built = await import("chargeweave-sdk");
  assert.equal(typeof built.chargeweave, "function");
  assert.equal(typeof built.readWebhook, "function");
});
