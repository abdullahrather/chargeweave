/**
 * What the app needs to be tried on a device: sites where guests can pay, and a station that
 * charges whoever has paid. Runs until somebody stops it.
 */
import { Charger } from "../../web/e2e/charger.ts";
import { call, invoiceDetails, newAddress, newPerson } from "../../web/e2e/people.ts";

const token = await newPerson("Mira Kowalski", newAddress("mira"));
const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Nordlicht Laden" }, token);
const parts = [
  { kind: "start", price: 0.35 },
  { kind: "energy", price: 0.5 },
];
await call("POST", `/organisations/${id}/price-lists`, { name: "Everyone", prices: { currency: "EUR", tax_percent: 19, parts } }, token);
await call("PUT", `/organisations/${id}/invoice-details`, invoiceDetails, token);

async function open(name: string, address: string, position: { latitude: number; longitude: number }, identity: string): Promise<Charger> {
  const site = await call<{ id: string }>("POST", `/organisations/${id}/sites`, { name, address, position }, token);
  await call("PUT", `/organisations/${id}/sites/${site.id}/guests`, { reserve: 50 }, token);
  const station = await call<{ id: string; password: string }>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Einfahrt", identity }, token);
  await call("PUT", `/organisations/${id}/stations/${station.id}/outlet`, { outlet: { plug: "ccs", kilowatts: 150 } }, token);
  const charger = await Charger.connect(id, identity, station.password);
  await charger.status(1, "Available");
  await charger.status(2, "Available");
  setInterval(() => void charger.call("Heartbeat", {}), 30_000);
  return charger;
}

await open("Markthalle", "Am Markt 2, Hannover", { latitude: 52.3719, longitude: 9.7363 }, "CW-2");
await open("Rathausplatz", "Rathausplatz 1, Bremen", { latitude: 53.0759, longitude: 8.8077 }, "CW-3");
const charger = await open("Hafen West", "Kai 4, Kiel", { latitude: 54.3176, longitude: 10.1366 }, "CW-1");

const wait = (seconds: number) => new Promise((resolve) => setTimeout(resolve, seconds * 1000));
let stopped = false;

async function charge(connectorId: number, idTag: string) {
  // Time to look at the app before the car is plugged in.
  await wait(12);
  stopped = false;
  const { transactionId } = await charger.call("StartTransaction", { connectorId, idTag, meterStart: 1000, timestamp: new Date().toISOString() });
  await charger.status(connectorId, "Charging");
  let wattHours = 0;
  while (!stopped) {
    wattHours += 240;
    await charger.measure(connectorId, transactionId as number, { wattHours, watts: 144_000, soc: Math.min(95, 38 + Math.floor(wattHours / 600)) });
    await wait(3);
  }
  await charger.stop(transactionId as number, wattHours);
  await charger.status(connectorId, "Available");
}

charger.answer = (action, payload) => {
  if (action === "RemoteStartTransaction") void charge(Number(payload.connectorId ?? 1), String(payload.idTag));
  if (action === "RemoteStopTransaction") stopped = true;
  return { status: "Accepted" };
};
console.log("ready");
