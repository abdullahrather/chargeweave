import { randomInt } from "node:crypto";
import { Charger } from "../web/e2e/charger.ts";
import { call, newAddress, newPerson } from "../web/e2e/people.ts";
import { until } from "./until.ts";

export type Partner = { state: string; version: string | null; reachable: boolean };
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
export async function network(name: string, server?: string) {
  const token = await newPerson("Mira Kowalski", newAddress("mira"), server);
  const { id } = await call<{ id: string }>("POST", `${server ?? ""}/organisations`, { name }, token);
  const ask = <T>(method: string, path: string, body?: unknown) =>
    call<T>(method, `${server ?? ""}/organisations/${id}${path}`, body, token);
  await ask("PUT", "/roaming", { country: "DE", party: letters(3) });
  return { id, ask };
}

export type Network = Awaited<ReturnType<typeof network>>;

/** A site with one station and a price, that partners see. */
export async function stationOf(there: Network) {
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


/** A car begins to charge for the card. Gives the number of the transaction. */
export async function start(charger: Charger, idTag: unknown): Promise<number> {
  const { transactionId } = await charger.call("StartTransaction", { connectorId: 1, idTag, meterStart: 1000, timestamp: new Date().toISOString() });
  await charger.status(1, "Charging");
  return transactionId as number;
}

/** What an organisation does and sees at its partners' stations. */
export const atPartners = ({ ask }: Network) => ({
  /** The only place in the city, once it has a free charging point and a price. */
  async site(city: string) {
    const site = await until("the site is there, with a free charging point", 90, async () =>
      (await ask<Site[]>("GET", `/partner-sites?search=${city}`)).find(({ free }) => free === 1),
    );
    const whose = { partner_id: site.partner_id, country_code: site.country_code, party_id: site.party_id };
    const query = new URLSearchParams({ country_code: site.country_code, party_id: site.party_id, id: site.id });
    const details = await until("its price", 90, async () => {
      const now = await ask<Details>("GET", `/partners/${site.partner_id}/site?${query}`);
      return now.tariffs.length > 0 && now;
    });
    return { site, whose, details };
  },

  async tell(command: object) {
    const { id } = await ask<Command>("POST", "/partner-commands", command);
    return until(`an answer to ${JSON.stringify(command)}`, 60, async () => {
      const now = await ask<Command>("GET", `/partner-commands/${id}`);
      return now.status !== "waiting" && now.status !== "sent" && now;
    });
  },

  going: () =>
    until("the session is told", 60, async () => {
      const [going] = await ask<Session[]>("GET", "/partner-sessions");
      return going?.goes_on && going;
    }),

  bills: (count: number) =>
    until(`${count} bills`, 90, async () => {
      const now = await ask<Bill[]>("GET", "/partner-bills");
      return now.length === count && now;
    }),
});
