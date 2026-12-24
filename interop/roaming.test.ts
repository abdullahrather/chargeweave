/**
 * Roaming between two servers that share nothing but a network, against the Docker Compose set-up
 * with roaming.yaml. See the README next to this file.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { atPartners, network, start, stationOf, type Partner } from "./network.ts";
import { until } from "./until.ts";

const OTHER = process.env.OTHER_API_URL ?? "http://localhost:8410";

test("a card of one server charges at a station of another", async (t) => {
  const [there, here] = await Promise.all([network("Südwind Laden"), network("Nordlicht Laden", OTHER)]);
  const charger = await stationOf(there);
  t.after(() => charger.close());
  let startedFor: unknown;
  charger.answer = (action, payload) => {
    if (action === "RemoteStartTransaction") startedFor = payload.idTag;
    return { status: "Accepted" };
  };
  await here.ask("POST", "/cards", { number: "04A1B2C3", label: "Van 7", at_partners: true });

  const invited = await here.ask<{ url: string; token: string }>("POST", "/partners", { name: "Südwind" });
  await there.ask("POST", "/partners/join", { name: "Nordlicht", url: invited.url, token: invited.token });
  for (const { ask } of [here, there]) {
    const [partner] = await ask<Partner[]>("GET", "/partners");
    assert.equal(partner.state, "connected");
    assert.equal(partner.version, "2.3.0");
  }

  const partners = atPartners(here);
  const { site, whose, details } = await partners.site("hannover");
  assert.deepEqual(details.tariffs[0].prices.map(({ kind, net }) => [kind, Number(net)]), [["energy", 0.5]]);
  const [point] = details.charging_points;
  assert.equal(Number(point.connectors[0].kilowatts), 22);

  await t.test("shown at the station", async () => {
    await until("the station takes the card", 90, async () => {
      const { idTagInfo } = await charger.call("Authorize", { idTag: "04A1B2C3" });
      return (idTagInfo as { status: string }).status === "Accepted";
    });
    const { idTagInfo } = await charger.call("Authorize", { idTag: "04FFFFFF" });
    assert.notEqual((idTagInfo as { status: string }).status, "Accepted", "a card that nobody knows");
    const transaction = await start(charger, "04A1B2C3");
    assert.equal((await partners.going()).card?.label, "Van 7");
    await charger.stop(transaction, 10_000);
    await charger.status(1, "Available");
    const [bill] = await partners.bills(1);
    assert.deepEqual([bill.kwh, bill.net, bill.gross, bill.expected_net].map(Number), [10, 5, 5.95, 5]);
    assert.deepEqual(bill.problems, []);
    assert.equal(bill.card?.label, "Van 7");
  });

  await t.test("started and stopped from afar", async () => {
    const ids = { location_id: site.id, evse_uid: point.uid, connector_id: point.connectors[0].id };
    const [card] = await here.ask<{ id: string }[]>("GET", "/cards");
    const started = await partners.tell({ kind: "start", ...whose, ...ids, card_id: card.id });
    assert.equal(started.answer, "ACCEPTED", JSON.stringify(started));
    const transaction = await start(charger, startedFor);
    const going = await partners.going();
    const stopped = await partners.tell({ kind: "stop", ...whose, session_id: going.id });
    assert.equal(stopped.answer, "ACCEPTED", JSON.stringify(stopped));
    await charger.stop(transaction, 4_000);
    await charger.status(1, "Available");
    const [bill] = await partners.bills(2);
    assert.deepEqual([bill.kwh, bill.net, bill.gross].map(Number), [4, 2, 2.38]);
    assert.deepEqual(bill.problems, []);
  });
});
