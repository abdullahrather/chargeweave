/** The SDK against a real server. Its own tests, in `sdk/`, only pretend one. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { chargeweave } from "../sdk/src/index.ts";
import { newAddress, newPerson } from "../web/e2e/people.ts";

const url = process.env.API_URL ?? "http://localhost:8400";

test("a program works with a key", async () => {
  const person = chargeweave({ url, key: await newPerson("Mira Kowalski", newAddress("mira")) });
  const { id: organisationId } = await person.createOrganisation({ body: { name: "SDK check" } });
  const made = await person.addApiKey({ path: { organisation_id: organisationId }, body: { name: "Reports", role: "viewer", days: 1 } });
  const site = await person.createSite({ path: { organisation_id: organisationId }, body: { name: "Harbour", address: "Kiel" } });

  const api = chargeweave({ url, key: made.key, organisationId });
  assert.deepEqual((await api.listSites()).map(({ name }) => name), ["Harbour"]);
  assert.equal((await api.getSite({ path: { site_id: site.id } })).address, "Kiel");
  // A key with this role may only look.
  await assert.rejects(api.deleteSite({ path: { site_id: site.id } }), { name: "ChargeweaveError", status: 403, code: "forbidden" });
  await assert.rejects(api.createSite({ body: { name: "", address: "Kiel" } }), ({ status, fields }) => status === 422 && "name" in fields);
});
