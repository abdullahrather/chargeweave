/**
 * Whole charging sessions with charger programs that others wrote, against the Docker Compose
 * set-up. Chargeweave has no code for any of them. See the README next to this file.
 */
import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { after, before, test } from "node:test";
import { mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { call, newAddress, newPerson } from "../web/e2e/people.ts";
import { until } from "./until.ts";

type Station = {
  online: boolean;
  ocpp_version: string | null;
  vendor: string | null;
  keeps_cards: boolean;
  connectors: { evse: number; status: string }[];
};
type Session = { id: string; card: string | null; ended_at: string | null; energy_wh: number | null; power_w: number | null; evse: number; doubt: string | null };
type Message = { answer: { content: string } | null };
type Command = { id: string; status: string };

// EVerest is the software of a real charger, with everything electrical simulated: the power
// electronics, the meter, the cable and the car.
const EVEREST = "ghcr.io/everest/everest-demo/manager:2025.10.0-single-phase";
const BROKER = "eclipse-mosquitto:2.0.22";

let token: string;
let base: string;
let site: string;
const containers: string[] = [];
const networks: string[] = [];
const folders: string[] = [];

const run = promisify(execFile);
// Never the blocking kind: it would hide that the API has closed an idle connection meanwhile, and
// the next request would fail.
const docker = async (...args: string[]) => (await run("docker", args)).stdout;

before(async () => {
  // Here, so that the download doesn't count as time the station takes to connect.
  if (process.env.EVEREST) for (const image of [BROKER, EVEREST]) await docker("pull", "--quiet", image);
  token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Interoperability" }, token);
  base = `/organisations/${id}`;
  site = (await call<{ id: string }>("POST", `${base}/sites`, { name: "Test bench", address: "-" }, token)).id;
  await call("POST", `${base}/cards`, { number: "04A1B2C3", label: "Van 7" }, token);
});

after(async () => {
  for (const name of containers) {
    try {
      await docker("rm", "--force", name);
    } catch {} // It never started.
  }
  for (const name of networks) {
    try {
      await docker("network", "rm", name);
    } catch {} // It was never made.
  }
  for (const folder of folders) await rm(folder, { recursive: true });
});

type Charger = {
  /** Starts the program so that it connects to the address with the identity and password. */
  start(name: string, address: string, identity: string, password: string): Promise<unknown>;
  /** Lets a car come, if the program doesn't do that by itself. */
  plugIn?(name: string): Promise<unknown>;
  version: string;
  vendor: string;
  /** Whether it can keep a list of cards. */
  keepsCards?: boolean;
  /** Whether its car takes 16 A from each phase, and less when it may only have less. */
  keepsLimits?: boolean;
};

/** From connecting to a finished session, started and stopped from the website's side. */
async function charge(identity: string, charger: Charger) {
  const added = await call<{ id: string; password: string }>("POST", `${base}/sites/${site}/stations`, { name: identity, identity }, token);
  const station = `${base}/stations/${added.id}`;
  const show = () => call<Station>("GET", station, undefined, token);
  const sessions = () => call<Session[]>("GET", `${base}/charging-sessions?station_id=${added.id}`, undefined, token);
  const tell = async (command: object) => {
    const { id } = await call<Command>("POST", `${station}/commands`, command, token);
    const done = await until(`an answer to ${JSON.stringify(command)}`, 40, async () => {
      const now = await call<Command>("GET", `${station}/commands/${id}`, undefined, token);
      return !["waiting", "sent"].includes(now.status) && now;
    });
    return done.status;
  };

  let circuit = "";
  if (charger.keepsLimits) {
    circuit = (await call<{ id: string }>("POST", `${base}/sites/${site}/circuits`, { name: identity, amps: 10 }, token)).id;
    await call("PUT", `${station}/wiring`, { wiring: { circuit_id: circuit, amps: 32, phases: "L1L2L3" } }, token);
  }

  const name = `chargeweave-interop-${identity}`;
  containers.push(name);
  // Docker Compose names its network after the project's folder.
  await charger.start(name, `ws://gateway:8401/ocpp/${base.split("/")[2]}`, identity, added.password);
  try {
    const ready = await until("the station is there and free", 90, async () => {
      const now = await show();
      return now.online && now.connectors.some(({ evse, status }) => evse === 1 && status === "available") && now;
    });
    assert.equal(ready.ocpp_version, charger.version);
    assert.equal(ready.vendor, charger.vendor);

    if (charger.keepsCards) await until("the station keeps the cards", 30, async () => (await show()).keeps_cards);

    assert.equal(await tell({ kind: "start", evse: 1 }), "accepted");
    await charger.plugIn?.(name);
    const going = await until("a session with energy", 60, async () => (await sessions()).find((session) => session.energy_wh));
    assert.equal(going.evse, 1);
    assert.equal(going.ended_at, null);
    assert.notEqual((await show()).connectors.find(({ evse }) => evse === 1)?.status, "available");

    if (charger.keepsLimits) {
      const power = async () => (await sessions())[0].power_w ?? 0;
      const [atTen, atSixteen] = [10 * 230 * 3, 16 * 230 * 3];
      await until("10 A from each phase", 60, async () => Math.abs((await power()) - atTen) < 0.05 * atTen);
      await call("PATCH", `${base}/circuits/${circuit}`, { name: identity, amps: 40 }, token);
      await until("all that the car takes", 60, async () => Math.abs((await power()) - atSixteen) < 0.05 * atSixteen);
      await call("PATCH", `${base}/circuits/${circuit}`, { name: identity, amps: 8 }, token);
      await until("less again", 60, async () => (await power()) < 8 * 230 * 3 * 1.05);
    }

    assert.equal(await tell({ kind: "stop", session_id: going.id }), "accepted");
    const [ended, ...others] = await until("the end of the session", 30, async () => {
      const now = await sessions();
      return now[0].ended_at !== null && now;
    });
    assert.deepEqual(others, [], "one session and no more");
    assert.equal(ended.doubt, null, "every report arrived");
    // OCPP 1.6 ends with whole watt-hours, so 150.06 becomes 150.
    assert.ok(ended.energy_wh! >= Math.floor(going.energy_wh!), "no energy is lost at the end");
  } catch (error) {
    try {
      const { stdout, stderr } = await run("docker", ["logs", "--tail", "60", name]);
      console.error(stdout, stderr);
    } catch {} // The test's own error says more.
    throw error;
  }
}

for (const [version, entry] of [
  ["1.6", "index_16.ts"],
  ["2.0.1", "index_201.ts"],
]) {
  test(`Solidstudio's virtual charge point, OCPP ${version}`, () =>
    charge(`SOLIDSTUDIO-${version}`, {
      version,
      vendor: "Solidstudio",
      start: (name, address, identity, password) =>
        docker(
          ...["run", "--detach", "--name", name, "--network", "chargeweave_default"],
          ...["--env", `WS_URL=${address}`, "--env", `CP_ID=${identity}`, "--env", `PASSWORD=${password}`],
          ...["--env", `ENTRY_POINT=${entry}`, "chargeweave-interop-solidstudio"],
        ),
    }));
}

for (const [version, vendor] of [
  ["1.6", "Pionix"],
  ["2.0.1", "EVerestVendor"],
  ["2.1", "EVerestVendor"],
]) {
  test(`EVerest, OCPP ${version}`, { skip: !process.env.EVEREST && "takes a download of 4 GB, set EVEREST=1" }, () =>
    charge(`EVEREST-${version}`, {
      version,
      vendor,
      keepsCards: true,
      keepsLimits: true,
      async start(name, address, identity, password) {
        // Its parts talk through a message broker, which it looks for in its own network.
        const broker = `${name}-broker`;
        containers.unshift(broker);
        await docker("run", "--detach", "--name", broker, "--network", "chargeweave_default", BROKER);
        await docker(
          ...["run", "--detach", "--name", name, "--network", `container:${broker}`],
          ...["--env", "MQTT_SERVER_ADDRESS=localhost", "--entrypoint", "bash"],
          ...["--volume", `${fileURLToPath(new URL("everest/start.sh", import.meta.url))}:/start.sh:ro`],
          ...[EVEREST, "/start.sh", version, address, identity, password],
        );
      },
      plugIn(name) {
        const car = "everest_external/nodered/1/carsim/cmd/execute_charging_session";
        const whatItDoes = "sleep 1;iec_wait_pwr_ready;sleep 1;draw_power_regulated 16,3;sleep 36000";
        return docker("exec", `${name}-broker`, "mosquitto_pub", "-t", car, "-m", whatItDoes);
      },
    }));
}

/** An organisation of its own, because its stations are all asked to get certificates. */
test("EVerest, Plug and Charge", { skip: !process.env.EVEREST && "takes a download of 4 GB, set EVEREST=1" }, async () => {
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Interoperability" }, token);
  const own = `/organisations/${id}`;
  const depot = await call<{ id: string }>("POST", `${own}/sites`, { name: "Depot", address: "-" }, token);
  const identity = "EVEREST-PNC";
  const added = await call<{ id: string; password: string }>("POST", `${own}/sites/${depot.id}/stations`, { name: identity, identity }, token);
  const station = `${own}/stations/${added.id}`;
  await call("POST", `${own}/plug-and-charge`, undefined, token);
  const contract = await call<{ card: { id: string }; certificate: string; key: string }>("POST", `${own}/contracts`, { label: "Van 7" }, token);
  const folder = await mkdtemp(join(tmpdir(), "chargeweave-contract-"));
  folders.push(folder);
  await writeFile(join(folder, "certificate.pem"), contract.certificate);
  await writeFile(join(folder, "key.pem"), contract.key);

  const name = `chargeweave-interop-${identity}`;
  const broker = `${name}-broker`;
  const cable = `${name}-cable`;
  containers.push(name, broker);
  networks.push(cable);
  // The car and the station talk over IPv6, which the network of Docker Compose doesn't have.
  await docker("network", "create", "--ipv6", cable);
  await docker("run", "--detach", "--name", broker, "--network", "chargeweave_default", "--sysctl", "net.ipv6.conf.all.disable_ipv6=0", BROKER);
  await docker("network", "connect", cable, broker);
  await docker(
    ...["run", "--detach", "--name", name, "--network", `container:${broker}`],
    ...["--env", "MQTT_SERVER_ADDRESS=localhost", "--entrypoint", "bash"],
    ...["--volume", `${fileURLToPath(new URL("everest/start.sh", import.meta.url))}:/start.sh:ro`, "--volume", `${folder}:/contract:ro`],
    ...[EVEREST, "/start.sh", "plug-and-charge", `ws://gateway:8401/ocpp/${id}`, identity, added.password],
  );
  const plugIn = () => {
    const car = "everest_external/nodered/1/carsim/cmd/execute_charging_session";
    const whatItDoes = "sleep 1;iso_wait_slac_matched;iso_start_v2g_session AC 86400 0;iso_wait_pwr_ready;iso_draw_power_regulated 16,3;sleep 36000";
    return docker("exec", broker, "mosquitto_pub", "-t", car, "-m", whatItDoes);
  };
  const sessions = () => call<Session[]>("GET", `${own}/charging-sessions`, undefined, token);
  const ready = async () => {
    const now = await call<Station>("GET", station, undefined, token);
    return now.online && now.connectors.some(({ evse, status }) => evse === 1 && status === "available");
  };
  try {
    await until("the station has a certificate", 120, async () => {
      // EVerest 2025.10 sometimes crashes when it gets its first one. Does nothing if it runs.
      await docker("start", name);
      const { stations } = await call<{ stations: { until: string | null }[] }>("GET", `${own}/plug-and-charge`, undefined, token);
      return stations[0]?.until;
    });
    // Whether it has crashed or is about to, from here on it runs with the certificate.
    await docker("restart", "--time", "5", name);
    await until("the station has gone", 60, async () => !(await call<Station>("GET", station, undefined, token)).online);
    await until("the station is back and free", 90, ready);

    await plugIn();
    const going = await until("a session with energy", 90, async () => (await sessions()).find((session) => session.energy_wh));
    assert.equal(going.card, "Van 7", "the car has paid with its contract");

    await call("POST", `${station}/commands`, { kind: "stop", session_id: going.id }, token);
    await until("the end of the session", 60, async () => (await sessions())[0].ended_at);
    // The car still has the contract from before.
    await call("POST", `${own}/contracts/${contract.card.id}/renew`, undefined, token);
    await docker("restart", "--time", "5", name);
    await until("the station has gone", 60, async () => !(await call<Station>("GET", station, undefined, token)).online);
    await until("the station is back and free", 90, ready);
    await plugIn();
    const answer = await until("the car is turned away", 90, async () => {
      const messages = await call<Message[]>("GET", `${station}/messages?action=Authorize`, undefined, token);
      return messages.length > 1 && messages[0].answer?.content;
    });
    assert.match(answer, /"certificateStatus":"CertificateRevoked"/);
    assert.equal((await sessions()).length, 1);
  } catch (error) {
    try {
      const { stdout, stderr } = await run("docker", ["logs", "--tail", "60", name]);
      console.error(stdout, stderr);
    } catch {} // The test's own error says more.
    throw error;
  }
});
