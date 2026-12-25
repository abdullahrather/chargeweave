import "server-only";
import type { Locale } from "@/i18n/locales";
import type { Lookup } from "./api/client";
import { sourcesOf } from "./sources";
import { listSites, listStations } from "./stations";

/** The names of the sites and stations with these IDs. Those that are gone have none. */
export async function namesOf(lang: Locale, id: string, wanted: (string | null | undefined)[]): Promise<Record<string, string>> {
  const known = new Set(wanted);
  known.delete(null);
  known.delete(undefined);
  if (known.size === 0) return {};
  const all = await Promise.all([listSites(lang, id), listStations(lang, id)]);
  return Object.fromEntries(all.flat().filter((one) => known.has(one.id)).map((one) => [one.id, one.name]));
}

export const placesIn = (lookups: Lookup[]) => sourcesOf(lookups).map(({ about }) => about);
