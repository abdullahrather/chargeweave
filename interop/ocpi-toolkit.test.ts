/**
 * Roaming with a network whose OCPI is by others: IZIVIA's toolkit, which also checks each message
 * that it gets. Against the Docker Compose set-up. See the README next to this file.
 */
import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { test, type TestContext } from "node:test";
import { promisify } from "node:util";
import { atPartners, network, start, stationOf, type Partner } from "./network.ts";
import { until } from "./until.ts";

type Price = { excl_vat: number; incl_vat: number | null };
type Things = {
  locations: { id: string; name: string; evses: { uid: string; status: string; connectors: { id: string; tariff_ids: string[] }[] }[] }[];
  tariffs: { id: string; currency: string; elements: { price_components: { type: string; price: number; vat: number }[] }[] }[];
  sessions: { id: string; status: string; kwh: number }[];
  bills: { id: string; session_id: string; total_cost: Price; total_energy: number }[];
  cards: { uid: string; valid: boolean }[];
};
type Told = Things & { asked: string[]; results: Record<string, { result: string }>; refused: string[] };

const run = promisify(execFile);
const docker = async (...args: string[]) => (await run("docker", args)).stdout.trim();

/** Starts the other network. Gives a way to tell it what to do. */
async function westwind(t: TestContext, name: string) {
  // Another name each time: Chargeweave goes on telling the partners of a run that failed.
  const container = `chargeweave-interop-${name}-${Date.now().toString(36)}`;
  t.after(async () => {
    if (!t.passed) console.error(await docker("logs", "--tail", "60", container).catch(String));
    await docker("rm", "--force", container).catch(() => {}); // It never started.
  });
  await docker(
    ...["run", "--detach", "--name", container, "--network", "chargeweave_default", "--publish", "127.0.0.1::8500"],
    ...["--env", `URL=http://${container}:8500`, "--env", "COUNTRY=NL", "--env", "PARTY=WWL"],
    "chargeweave-interop-ocpi-toolkit",
  );
  const address = `http://${(await docker("port", container, "8500")).split("\n")[0]}`;
  const ask = async <T>(what: string, body = ""): Promise<T> => {
    const response = await fetch(`${address}/test/${what}`, { method: "POST", body });
    const text = await response.text();
    if (!response.ok) throw new Error(`${what}: ${text}`);
    return JSON.parse(text) as T;
  };
  await until("the other network is there", 30, () => ask<Told>("told").catch(() => false as const));
  return ask;
}

test("they register with us, and their driver charges at our station", async (t) => {
  const [theirs, ours] = await Promise.all([westwind(t, "drivers"), network("Nordlicht Laden")]);
  const charger = await stationOf(ours);
  t.after(() => charger.close());
  let startedFor: unknown;
  charger.answer = (action, payload) => {
    if (action === "RemoteStartTransaction") startedFor = payload.idTag;
    return { status: "Accepted" };
  };
  for (const [number, label] of [["04A1B2C3", "Van 7"], ["04A1B2C4", "Van 8"], ["04A1B2C5", "Van 9"]])
    await ours.ask("POST", "/cards", { number, label, at_partners: true });

  const invited = await ours.ask<{ url: string; token: string }>("POST", "/partners", { name: "Westwind" });
  await theirs("register", JSON.stringify({ url: invited.url, token: invited.token }));
  const [partner] = await ours.ask<Partner[]>("GET", "/partners");
  assert.equal(partner.state, "connected");
  assert.equal(partner.version, "2.2.1");

  const told = (what: string, find: (now: Told) => unknown) =>
    until(what, 90, async () => {
      const now = await theirs<Told>("told");
      return find(now) && now;
    });
  const { locations, tariffs } = await told("they know our site, price and cards", (now) => now.locations.length && now.tariffs.length && now.cards.length === 3);
  assert.equal(locations[0].name, "Harbour");
  const [evse] = locations[0].evses;
  assert.equal(evse.status, "AVAILABLE");
  assert.deepEqual(evse.connectors[0].tariff_ids, [tariffs[0].id]);
  const [price] = tariffs[0].elements[0].price_components;
  assert.deepEqual([price.type, price.price, price.vat], ["ENERGY", 0.5, 19]);

  await t.test("with a card that they are asked about", async () => {
    await until("the station takes the card", 90, async () => {
      const { idTagInfo } = await charger.call("Authorize", { idTag: "04D1E2F3" });
      return (idTagInfo as { status: string }).status === "Accepted";
    });
    assert.ok((await theirs<Told>("told")).asked.includes("04D1E2F3"));
    const transaction = await start(charger, "04D1E2F3");
    await told("the session and the charging point", (now) => now.sessions[0]?.status === "ACTIVE" && now.locations[0].evses[0].status === "CHARGING");
    await charger.stop(transaction, 10_000);
    await charger.status(1, "Available");
    const { bills, sessions } = await told("the bill", (now) => now.bills.length === 1 && now.sessions[0].status === "COMPLETED");
    assert.equal(bills[0].session_id, sessions[0].id);
    assert.deepEqual([bills[0].total_energy, bills[0].total_cost.excl_vat, bills[0].total_cost.incl_vat], [10, 5, 5.95]);
  });

  await t.test("started and stopped from their app", async () => {
    const at = { location: locations[0].id, evse: evse.uid, connector: evse.connectors[0].id };
    assert.equal((await theirs<{ result: string }>("start", JSON.stringify(at))).result, "ACCEPTED");
    await told("the station starts", (now) => now.results["START-1"]?.result === "ACCEPTED");
    const transaction = await start(charger, startedFor);
    const { sessions } = await told("the session", (now) => now.sessions.some(({ status }) => status === "ACTIVE"));
    const going = sessions.find(({ status }) => status === "ACTIVE")!;
    assert.equal((await theirs<{ result: string }>("stop", going.id)).result, "ACCEPTED");
    await told("the station stops", (now) => now.results["STOP-1"]?.result === "ACCEPTED");
    await charger.stop(transaction, 4_000);
    await charger.status(1, "Available");
    const { bills } = await told("the second bill", (now) => now.bills.length === 2);
    assert.equal(bills.find((bill) => bill.session_id === going.id)?.total_cost.incl_vat, 2.38);
  });

  await t.test("they read everything again, in pages", async () => {
    const [read, pushed] = [await theirs<Things>("read"), await theirs<Told>("told")];
    for (const kind of ["locations", "tariffs", "sessions", "bills"] as const)
      assert.deepEqual(read[kind].map(({ id }) => id).sort(), pushed[kind].map(({ id }) => id).sort(), kind);
    assert.deepEqual(read.cards.map(({ uid }) => uid).sort(), ["04A1B2C3", "04A1B2C4", "04A1B2C5"]);
  });

  await t.test("they ask about our cards", async () => {
    assert.equal((await theirs<{ allowed: string }>("authorize", "04A1B2C3")).allowed, "ALLOWED");
    await assert.rejects(theirs("authorize", "04FFFFFF"), /no such token/);
  });

  assert.deepEqual((await theirs<Told>("told")).refused, [], "nothing that we sent was wrong");
  await theirs("end");
  assert.equal((await ours.ask<Partner[]>("GET", "/partners"))[0].state, "ended");
});

test("we register with them, and our card charges at their station", async (t) => {
  const [theirs, ours] = await Promise.all([westwind(t, "stations"), network("Nordlicht Laden")]);
  const card = await ours.ask<{ id: string }>("POST", "/cards", { number: "04A1B2C3", label: "Van 7", at_partners: true });
  const invited = await theirs<{ url: string; token: string }>("invite");
  const joined = await ours.ask<Partner & { id: string }>("POST", "/partners/join", { name: "Westwind", ...invited });
  assert.equal(joined.state, "connected");
  assert.equal(joined.version, "2.2.1");

  const partners = atPartners(ours);
  const { site, whose, details } = await partners.site("bremerhaven");
  assert.deepEqual(details.tariffs[0].prices.map(({ kind, net }) => [kind, Number(net)]), [["energy", 0.5]]);
  const [point] = details.charging_points;

  const ids = { location_id: site.id, evse_uid: point.uid, connector_id: point.connectors[0].id };
  const started = await partners.tell({ kind: "start", ...whose, ...ids, card_id: card.id });
  assert.equal(started.answer, "ACCEPTED", JSON.stringify(started));
  const going = await partners.going();
  assert.equal(going.card?.label, "Van 7");
  const stopped = await partners.tell({ kind: "stop", ...whose, session_id: going.id });
  assert.equal(stopped.answer, "ACCEPTED", JSON.stringify(stopped));
  const [bill] = await partners.bills(1);
  assert.deepEqual([bill.kwh, bill.net, bill.gross, bill.expected_net].map(Number), [10, 5, 5.95, 5]);
  assert.deepEqual(bill.problems, []);
  assert.equal(bill.card?.label, "Van 7");

  assert.deepEqual((await theirs<Told>("told")).refused, [], "nothing that we sent was wrong");
  await ours.ask("DELETE", `/partners/${joined.id}`);
  assert.equal((await ours.ask<Partner[]>("GET", "/partners"))[0].state, "ended");
});
