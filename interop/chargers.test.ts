/**
 * Whole charging sessions with charger programs that others wrote, against the Docker Compose
 * set-up. Chargeweave has no code for any of them. See the README next to this file.
 */
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";
import { call, newAddress, newPerson } from "../web/e2e/people.ts";

type Station = {
  online: boolean;
  ocpp_version: string | null;
  vendor: string | null;
  connectors: { evse: number; status: string }[];
};
type Session = { id: string; ended_at: string | null; energy_wh: number | null; evse: number; doubt: string | null };
type Command = { id: string; status: string };

// EVerest is the software of a real charger, with everything electrical simulated: the power
// electronics, the meter, the cable and the car.
const EVEREST = "ghcr.io/everest/everest-demo/manager:2025.10.0-single-phase";
const BROKER = "eclipse-mosquitto:2.0.22";

let token: string;
let base: string;
let site: string;
const containers: string[] = [];

const docker = (...args: string[]) => execFileSync("docker", args, { encoding: "utf8" });

before(async () => {
  // Before the first request: the download takes minutes, and the API doesn't keep a connection that long.
  if (process.env.EVEREST) for (const image of [BROKER, EVEREST]) docker("pull", "--quiet", image);
  token = await newPerson("Mira Kowalski", newAddress("mira"));
  const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Interoperability" }, token);
  base = `/organisations/${id}`;
  site = (await call<{ id: string }>("POST", `${base}/sites`, { name: "Test bench", address: "-" }, token)).id;
});

after(() => {
  for (const name of containers) {
    try {
      docker("rm", "--force", name);
    } catch {} // It never started.
  }
});

/** Asks until the answer is as wanted. */
async function until<T>(what: string, seconds: number, ask: () => Promise<T | undefined | false>): Promise<T> {
  for (const end = Date.now() + seconds * 1000; Date.now() < end; ) {
    const answer = await ask();
    if (answer) return answer;
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`waited ${seconds} seconds in vain: ${what}`);
}

type Charger = {
  /** Starts the program so that it connects to the address with the identity and password. */
  start(name: string, address: string, identity: string, password: string): void;
  /** Lets a car come, if the program doesn't do that by itself. */
  plugIn?(name: string): void;
  version: string;
  vendor: string;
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

  const name = `chargeweave-interop-${identity}`;
  containers.push(name);
  // Docker Compose names its network after the project's folder.
  charger.start(name, `ws://gateway:8401/ocpp/${base.split("/")[2]}`, identity, added.password);
  try {
    const ready = await until("the station is there and free", 90, async () => {
      const now = await show();
      return now.online && now.connectors.some(({ evse, status }) => evse === 1 && status === "available") && now;
    });
    assert.equal(ready.ocpp_version, charger.version);
    assert.equal(ready.vendor, charger.vendor);

    assert.equal(await tell({ kind: "start", evse: 1 }), "accepted");
    charger.plugIn?.(name);
    const going = await until("a session with energy", 60, async () => (await sessions()).find((session) => session.energy_wh));
    assert.equal(going.evse, 1);
    assert.equal(going.ended_at, null);
    assert.notEqual((await show()).connectors.find(({ evse }) => evse === 1)?.status, "available");

    assert.equal(await tell({ kind: "stop", session_id: going.id }), "accepted");
    const [ended, ...others] = await until("the end of the session", 30, async () => {
      const now = await sessions();
      return now[0].ended_at !== null && now;
    });
    assert.deepEqual(others, [], "one session and no more");
    assert.equal(ended.doubt, null, "every report arrived");
    assert.ok(ended.energy_wh! >= going.energy_wh!, "no energy is lost at the end");
  } catch (error) {
    try {
      console.error(docker("logs", "--tail", "60", name));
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
]) {
  test(`EVerest, OCPP ${version}`, { skip: !process.env.EVEREST && "takes a download of 4 GB, set EVEREST=1" }, () =>
    charge(`EVEREST-${version}`, {
      version,
      vendor,
      start(name, address, identity, password) {
        // Its parts talk through a message broker, which it looks for in its own network.
        const broker = `${name}-broker`;
        containers.unshift(broker);
        docker("run", "--detach", "--name", broker, "--network", "chargeweave_default", BROKER);
        docker(
          ...["run", "--detach", "--name", name, "--network", `container:${broker}`],
          ...["--env", "MQTT_SERVER_ADDRESS=localhost", "--entrypoint", "bash"],
          ...["--volume", `${fileURLToPath(new URL("everest/start.sh", import.meta.url))}:/start.sh:ro`],
          ...[EVEREST, "/start.sh", version, address, identity, password],
        );
      },
      plugIn(name) {
        const car = "everest_external/nodered/1/carsim/cmd/execute_charging_session";
        const whatItDoes = "sleep 1;iec_wait_pwr_ready;sleep 1;draw_power_regulated 16,3;sleep 36000";
        docker("exec", `${name}-broker`, "mosquitto_pub", "-t", car, "-m", whatItDoes);
      },
    }));
}
