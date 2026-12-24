/** The plan of a site: which square each station is on, by its id. */
export type Spot = { column: number; row: number };
export type Plan = Readonly<Record<string, Spot>>;

/** As many squares as the API takes, in each direction. */
const MOST = 40;

/** How many squares are needed, with some to spare. */
export function sizeOf(plan: Plan, spare = 0, least = { columns: 1, rows: 1 }): { columns: number; rows: number } {
  const spots = Object.values(plan);
  const size = (last: number[], least: number) => Math.min(MOST, Math.max(least, ...last.map((one) => one + 1 + spare)));
  return {
    columns: size(spots.map(({ column }) => column), least.columns),
    rows: size(spots.map(({ row }) => row), least.rows),
  };
}

export function whoIsOn(plan: Plan, { column, row }: Spot): string | undefined {
  return Object.keys(plan).find((id) => plan[id].column === column && plan[id].row === row);
}

/** Puts a station on a square. If there is another one, they change places. */
export function put(plan: Plan, id: string, spot: Spot): Plan {
  if (![spot.column, spot.row].every((one) => one >= 0 && one < MOST)) return plan;
  const other = whoIsOn(plan, spot);
  if (other === id) return plan;
  if (!other) return { ...plan, [id]: spot };
  // One that isn't on the plan yet has no place to give.
  return plan[id] ? { ...plan, [id]: spot, [other]: plan[id] } : plan;
}

export function takeOff(plan: Plan, id: string): Plan {
  return Object.fromEntries(Object.entries(plan).filter(([one]) => one !== id));
}

/** Puts the stations on the first free squares, row by row. */
export function fillRows(plan: Plan, ids: string[], columns: number): Plan {
  const filled: Record<string, Spot> = { ...plan };
  let square = 0;
  for (const id of ids) {
    let spot: Spot;
    do {
      spot = { column: square % columns, row: Math.floor(square / columns) };
      square += 1;
    } while (whoIsOn(filled, spot));
    if (spot.row >= MOST) break;
    filled[id] = spot;
  }
  return filled;
}
