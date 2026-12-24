import type { components } from "./api/schema";
import { atSite } from "./site-pages";

export type Hit = components["schemas"]["Hit"];

export type Entry = { kind: "page" | Hit["kind"]; href: string; name: string; about?: string };

/** Whether all the words are in the text, wherever, as the API looks for them. */
export function hasWords(text: string, query: string): boolean {
  const lower = text.toLowerCase();
  return query.toLowerCase().split(/\s+/).every((word) => lower.includes(word));
}

/** Where a hit is shown. `base` is the path of the organisation. */
export function entryOf(base: string, { kind, id, name, about }: Hit): Entry {
  const page = {
    station: `stations/${id}`,
    site: atSite("stations", id),
    ticket: `tickets/${id}`,
    vehicle: `vehicles/${id}`,
    card: `cards?${new URLSearchParams({ search: about })}`,
  }[kind];
  return { kind, href: `${base}/${page}`, name, about };
}

/** The entry `step` further on, round and round. */
export function neighbour(entries: Entry[], current: Entry | undefined, step: 1 | -1): Entry | undefined {
  const at = entries.findIndex((entry) => entry.href === current?.href);
  return entries.at((at + step) % entries.length);
}
