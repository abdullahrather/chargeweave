import type { GuestSite, GuestStation, Plug } from "./api/client";

export const PLUGS: Plug[] = ["type_2", "ccs", "chademo"];
/** What people look for: at the shops, at the motorway, and in a hurry. */
export const POWERS = [11, 50, 150];

export type Wanted = { plug: Plug | ""; kilowatts: number };

/** Whether a car finds there what its driver looks for. Sites that don't say so are left out then. */
export function fits(site: GuestSite, { plug, kilowatts }: Wanted): boolean {
  return (!plug || site.plugs.includes(plug)) && (site.kilowatts ?? 0) >= kilowatts;
}

type Edges = { south: number; west: number; north: number; east: number };

/** The section of the world that a map shows. Its own longitudes go on beyond 180 degrees when it is moved around the globe. */
export function sectionOf({ south, west, north, east }: Edges): Edges {
  const everywhere = east - west >= 360;
  const around = (longitude: number) => ((((longitude + 180) % 360) + 360) % 360) - 180;
  return {
    south: Math.max(-90, south),
    north: Math.min(90, north),
    west: everywhere ? -180 : around(west),
    east: everywhere ? 180 : around(east),
  };
}

/** Whether all stations have the same prices, so that they need to be said only once. */
export function samePrices(stations: GuestStation[]): boolean {
  return new Set(stations.map(({ prices }) => JSON.stringify(prices))).size <= 1;
}
