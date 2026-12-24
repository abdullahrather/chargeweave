/**
 * Roaming between two servers that share nothing but a network, against the Docker Compose set-up
 * with roaming.yaml. See the README next to this file.
 */
import assert from "node:assert/strict";
import { randomInt } from "node:crypto";
import { test } from "node:test";
import { Charger } from "../web/e2e/charger.ts";
import { call, newAddress, newPerson } from "../web/e2e/people.ts";
import { until } from "./until.ts";

const OTHER = process.env.OTHER_API_URL ?? "http://localhost:8410";

type Partner = { state: string; version: string | null; reachable: boolean };
type Site = { partner_id: string; country_code: string; party_id: string; id: string; free: number };
type Details = {
  charging_points: { uid: string; connectors: { id: string; kilowatts: string }[] }[];
  tariffs: { prices: { kind: string; net: string }[] }[];
};
type Session = Pick<Site, "partner_id" | "country_code" | "party_id" | "id"> & { goes_on: boolean; card: { label: string } | null };
type Bill = { kwh: string; net: string; gross: string; expected_net: string; problems: string[]; card: { label: string } | null };
type Command = { id: string; status: string; answer: string | null };

const letters = (count: number) => Array.from({ length: count }, () => String.fromCharCode(65 + randomInt(26))).join("");

/** A new organisation with a party ID. Gives its ID and a way to ask its server. */
async function network(name: string, server?: string) {
  const token = await newPerson("Mira Kowalski", newAddress("mira"), server);
  const { id } = await call<{ id: string }>("POST", `${server ?? ""}/organisations`, { name }, token);
  const ask = <T>(method: string, path: string, body?: unknown) =>
    call<T>(method, `${server ?? ""}/organisations/${id}${path}`, body, token);
  await ask("PUT", "/roaming", { country: letters(2), party: letters(3) });
  return { id, ask };
}

/** A site with one station and a price, that partners see. */
async function stationOf(there: Awaited<ReturnType<typeof network>>) {
  const position = { latitude: 52.38, longitude: 9.73 };
  const site = await there.ask<{ id: string }>("POST", "/sites", { name: "Harbour", address: "Hannover", position });
  const station = await there.ask<{ id: string; password: string }>("POST", `/sites/${site.id}/stations`, { name: "Quay", identity: "CW-1" });
  await there.ask("PUT", `/stations/${station.id}/outlet`, { outlet: { plug: "type_2", kilowatts: 22 } });
  const prices = { currency: "EUR", tax_percent: 19, idle_free_minutes: 0, parts: [{ kind: "energy", price: 0.595 }] };
  const list = await there.ask<{ id: string }>("POST", "/price-lists", { name: "Usual", prices });
  await there.ask("PUT", "/usual-price-list", { price_list_id: list.id });
  const address = { street: "Lange Laube 7", postal_code: "30159", city: "Hannover", country: "DEU" };
  await there.ask("PUT", `/sites/${site.id}/roaming`, { address });
  const charger = await Charger.connect(there.id, "CW-1", station.password);
  await charger.status(1, "Available");
  return charger;
}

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

  const site = await until("the site is there, with a free charging point", 60, async () =>
    (await here.ask<Site[]>("GET", "/partner-sites?search=hannover")).find(({ free }) => free === 1),
  );
  const whose = { partner_id: site.partner_id, country_code: site.country_code, party_id: site.party_id };
  const query = new URLSearchParams({ country_code: site.country_code, party_id: site.party_id, id: site.id });
  const details = await until("its price", 60, async () => {
    const now = await here.ask<Details>("GET", `/partners/${site.partner_id}/site?${query}`);
    return now.tariffs.length > 0 && now;
  });
  assert.deepEqual(details.tariffs[0].prices.map(({ kind, net }) => [kind, Number(net)]), [["energy", 0.5]]);
  const [point] = details.charging_points;
  assert.equal(Number(point.connectors[0].kilowatts), 22);

  const tell = async (command: object) => {
    const { id } = await here.ask<Command>("POST", "/partner-commands", command);
    return until(`an answer to ${JSON.stringify(command)}`, 60, async () => {
      const now = await here.ask<Command>("GET", `/partner-commands/${id}`);
      return now.status !== "waiting" && now.status !== "sent" && now;
    });
  };
  const sessionThere = () =>
    until("the session is told", 60, async () => {
      const [going] = await here.ask<Session[]>("GET", "/partner-sessions");
      return going?.goes_on && going;
    });
  const bills = (count: number) =>
    until(`${count} bills`, 90, async () => {
      const now = await here.ask<Bill[]>("GET", "/partner-bills");
      return now.length === count && now;
    });
  const start = async (idTag: unknown) => {
    const { transactionId } = await charger.call("StartTransaction", { connectorId: 1, idTag, meterStart: 1000, timestamp: new Date().toISOString() });
    await charger.status(1, "Charging");
    return transactionId as number;
  };

  await t.test("shown at the station", async () => {
    await until("the station takes the card", 60, async () => {
      const { idTagInfo } = await charger.call("Authorize", { idTag: "04A1B2C3" });
      return (idTagInfo as { status: string }).status === "Accepted";
    });
    const { idTagInfo } = await charger.call("Authorize", { idTag: "04FFFFFF" });
    assert.notEqual((idTagInfo as { status: string }).status, "Accepted", "a card that nobody knows");
    const transaction = await start("04A1B2C3");
    assert.equal((await sessionThere()).card?.label, "Van 7");
    await charger.stop(transaction, 10_000);
    await charger.status(1, "Available");
    const [bill] = await bills(1);
    assert.deepEqual([bill.kwh, bill.net, bill.gross, bill.expected_net].map(Number), [10, 5, 5.95, 5]);
    assert.deepEqual(bill.problems, []);
    assert.equal(bill.card?.label, "Van 7");
  });

  await t.test("started and stopped from afar", async () => {
    const ids = { location_id: site.id, evse_uid: point.uid, connector_id: point.connectors[0].id };
    const [card] = await here.ask<{ id: string }[]>("GET", "/cards");
    const started = await tell({ kind: "start", ...whose, ...ids, card_id: card.id });
    assert.equal(started.answer, "ACCEPTED", JSON.stringify(started));
    const transaction = await start(startedFor);
    const going = await sessionThere();
    const stopped = await tell({ kind: "stop", ...whose, session_id: going.id });
    assert.equal(stopped.answer, "ACCEPTED", JSON.stringify(stopped));
    await charger.stop(transaction, 4_000);
    await charger.status(1, "Available");
    const [bill] = await bills(2);
    assert.deepEqual([bill.kwh, bill.net, bill.gross].map(Number), [4, 2, 2.38]);
    assert.deepEqual(bill.problems, []);
  });
});
