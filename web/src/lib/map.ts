import type { Site } from "./api/client";
import type { Counts } from "./station-state";

export type Position = NonNullable<Site["position"]>;

/** A site on the map, with what its charging points do. */
export type Place = { id: string; name: string; address: string; position: Position; counts: Counts };

/** As it is typed and shown: about a metre exact. */
export function writePosition({ latitude, longitude }: Position): string {
  return `${latitude.toFixed(5)}, ${longitude.toFixed(5)}`;
}

/** Reads "54.3233, 10.1394" and, as people write it in German, "54,3233; 10,1394". */
export function readPosition(text: string): Position | null {
  const number = String.raw`([+-]?\d{1,3}(?:[.,]\d+)?)°?`;
  const found = text.trim().match(new RegExp(String.raw`^${number}(?:\s*[,;]\s*|\s+)${number}$`));
  if (!found) return null;
  const [latitude, longitude] = [found[1], found[2]].map((part) => Number(part.replace(",", ".")));
  return Math.abs(latitude) <= 90 && Math.abs(longitude) <= 180 ? { latitude, longitude } : null;
}

export type Group<T> = { places: T[]; position: Position };

/** How close together two places are drawn before they become one, in pixels. */
const NEAR = 72;

/** Puts places together that would cover each other on a map with this zoom. */
export function groupPlaces<T extends { position: Position }>(places: T[], zoom: number): Group<T>[] {
  const world = 512 * 2 ** zoom;
  const cells = new Map<string, { x: number; y: number; places: T[] }[]>();
  const groups: { x: number; y: number; places: T[] }[] = [];
  for (const place of places) {
    const { x, y } = project(place.position, world);
    const [column, row] = [Math.floor(x / NEAR), Math.floor(y / NEAR)];
    let nearest: (typeof groups)[number] | undefined;
    let distance = NEAR;
    for (const across of [-1, 0, 1]) {
      for (const down of [-1, 0, 1]) {
        for (const group of cells.get(`${column + across} ${row + down}`) ?? []) {
          const apart = Math.hypot(group.x - x, group.y - y);
          if (apart < distance) [nearest, distance] = [group, apart];
        }
      }
    }
    if (nearest) {
      nearest.places.push(place);
      continue;
    }
    const group = { x, y, places: [place] };
    groups.push(group);
    const cell = cells.get(`${column} ${row}`);
    if (cell) cell.push(group);
    else cells.set(`${column} ${row}`, [group]);
  }
  return groups.map((group) => ({ places: group.places, position: middle(group.places) }));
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

function middle(places: { position: Position }[]): Position {
  const mean = (values: number[]) => values.reduce((sum, value) => sum + value, 0) / values.length;
  return {
    latitude: mean(places.map(({ position }) => position.latitude)),
    longitude: mean(places.map(({ position }) => position.longitude)),
  };
}

export function sumCounts(all: Counts[]): Counts {
  const sum = { free: 0, charging: 0, busy: 0, outOfOrder: 0, offline: 0 };
  for (const counts of all) for (const key of Object.keys(sum) as (keyof Counts)[]) sum[key] += counts[key];
  return sum;
}
