import type { Plug, Site } from './api/client';

export type Position = Site['position'];
/** West, south, east and north, in degrees. */
export type Bounds = [number, number, number, number];
export type Group = { sites: Site[]; position: Position };

export const EUROPE: Bounds = [-11, 36, 31, 61];
export const CLOSEST = 18;
export const PLUGS: Plug[] = ['type_2', 'ccs', 'chademo'];
/** What people look for: at the shops, at the motorway, and in a hurry. */
export const POWERS = [11, 50, 150];

export type Wanted = { freeNow: boolean; plug?: Plug; kilowatts?: number };

/** Whether a driver finds there what they look for. Sites that don't say so are left out then. */
export function fits(site: Site, { freeNow, plug, kilowatts }: Wanted): boolean {
  return (!freeNow || site.free > 0) && (!plug || site.plugs.includes(plug)) && (site.kilowatts ?? 0) >= (kilowatts ?? 0);
}

/** What the API is asked for. A map that is moved around the globe goes on beyond 180 degrees. */
export function sectionOf([west, south, east, north]: Bounds) {
  const everywhere = east - west >= 360;
  const around = (longitude: number) => ((((longitude + 180) % 360) + 360) % 360) - 180;
  return {
    south: Math.max(-90, south),
    north: Math.min(90, north),
    west: everywhere ? -180 : around(west),
    east: everywhere ? 180 : around(east),
  };
}

/** How close together two sites are drawn before they become one, in points. */
const NEAR = 64;

/** Puts sites together that would cover each other on a map with this zoom. */
export function groupSites(sites: Site[], zoom: number): Group[] {
  const world = 512 * 2 ** zoom;
  const groups: { x: number; y: number; sites: Site[] }[] = [];
  for (const site of sites) {
    const { x, y } = project(site.position, world);
    const near = groups.find((group) => Math.hypot(group.x - x, group.y - y) < NEAR);
    if (near) near.sites.push(site);
    else groups.push({ x, y, sites: [site] });
  }
  return groups.map(({ sites }) => ({ sites, position: middle(sites) }));
}

/** Web Mercator, which web maps are drawn in. */
function project({ latitude, longitude }: Position, world: number) {
  // The poles are infinitely far away in it, so maps end at 85 degrees.
  const angle = (Math.max(-85, Math.min(85, latitude)) * Math.PI) / 180;
  return {
    x: ((longitude + 180) / 360) * world,
    y: (0.5 - Math.log(Math.tan(Math.PI / 4 + angle / 2)) / (2 * Math.PI)) * world,
  };
}

function middle(sites: Site[]): Position {
  const mean = (values: number[]) => values.reduce((sum, value) => sum + value, 0) / values.length;
  return { latitude: mean(sites.map((site) => site.position.latitude)), longitude: mean(sites.map((site) => site.position.longitude)) };
}

export function boundsOf(sites: Site[]): Bounds {
  const latitudes = sites.map((site) => site.position.latitude);
  const longitudes = sites.map((site) => site.position.longitude);
  return [Math.min(...longitudes), Math.min(...latitudes), Math.max(...longitudes), Math.max(...latitudes)];
}
