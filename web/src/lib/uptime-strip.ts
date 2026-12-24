import type { Downtime } from "./api/client";
import { lastMonths } from "./revenue";

/** When a month begins by the clock in Germany, which is an hour further ahead in summer. */
export function beginOf(month: string): number {
  const number = Number(month.slice(5));
  return Date.parse(`${month}-01T00:00:00+0${number >= 4 && number <= 10 ? 2 : 1}:00`);
}

/** The months before and after, such as "2027-01". */
export function around(month: string): { before: string; after: string } {
  const [year, number] = [Number(month.slice(0, 4)), Number(month.slice(5))];
  const after = number === 12 ? `${year + 1}-01` : `${year}-${String(number + 1).padStart(2, "0")}`;
  return { before: lastMonths(`${month}-01`, 2)[1], after };
}

/** The month that was asked for, but none that is still to come. `today` is such as "2027-01-08". */
export function chosenMonth(asked: string, today: string): string {
  const now = today.slice(0, 7);
  return /^20\d\d-(0[1-9]|1[0-2])$/.test(asked) && asked < now ? asked : now;
}

export type Piece = { kind: Downtime["state"] | "up"; left: number; width: number };

type Span = { from: number; to: number };

/** Where on a strip of the month something lies, in percent. Null if that is somewhere else. */
export function place({ from, to }: Span, month: Span): Omit<Piece, "kind"> | null {
  const [start, end] = [Math.max(from, month.from), Math.min(to, month.to)];
  if (end <= start) return null;
  const share = (time: number) => (time / (month.to - month.from)) * 100;
  return { left: share(start - month.from), width: share(end - start) };
}

/** What a charging point's strip shows, from the bottom to the top. */
export function piecesOf(
  { month, evse, since, now }: { month: string; evse: number; since: string; now: number },
  downtimes: Downtime[],
): Piece[] {
  const whole = { from: beginOf(month), to: beginOf(around(month).after) };
  const known = Date.parse(since);
  const pieces: Piece[] = [];
  const add = (kind: Piece["kind"], from: number, to: number) => {
    // It isn't measured before the point was known.
    const where = place({ from: Math.max(from, known), to: Math.min(to, now) }, whole);
    if (where) pieces.push({ kind, ...where });
  };
  add("up", known, now);
  // Without a connection nobody knows what else was wrong, so that is on top.
  const order = { unavailable: 0, faulted: 1, offline: 2 };
  for (const one of downtimes.toSorted((a, b) => order[a.state] - order[b.state])) {
    if (one.evse === null || one.evse === evse) add(one.state, Date.parse(one.began_at), one.ended_at ? Date.parse(one.ended_at) : now);
  }
  return pieces;
}
