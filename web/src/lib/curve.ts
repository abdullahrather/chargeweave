/** Round steps from 0 to at least the highest value, four or five of them. */
export function valueSteps(highest: number): number[] {
  return stepsBetween(0, highest);
}

/** The same, but from the lowest value if that is below 0. */
export function stepsBetween(lowest: number, highest: number): number[] {
  const low = Math.min(lowest, 0);
  const high = Math.max(highest, 0);
  const least = Math.max(high - low, 1e-9) / 4;
  const size = 10 ** Math.floor(Math.log10(least));
  const step = [1, 2, 2.5, 5, 10].map((factor) => factor * size).find((step) => step >= least * (1 - 1e-9))!;
  const first = Math.floor(low / step + 1e-9);
  const last = Math.max(first + 1, Math.ceil(high / step - 1e-9));
  return Array.from({ length: last - first + 1 }, (_, i) => Number(((first + i) * step).toPrecision(12)));
}

const MINUTE = 60_000;
const DAY = 24 * 60;

/** Moments on the time axis, in milliseconds from the start: at most four, at round times,
 * so that they fit on a phone. */
export function timeSteps(length: number): number[] {
  const minutes = length / MINUTE;
  const step = [1, 2, 5, 10, 15, 30, 60, 120, 240, 480].find((step) => minutes / step < 4) ?? Math.ceil(minutes / 4 / DAY) * DAY;
  return Array.from({ length: Math.floor(minutes / step) + 1 }, (_, i) => i * step * MINUTE);
}

/** Which of the rising positions is closest. */
export function nearest(positions: number[], position: number): number {
  let best = 0;
  positions.forEach((candidate, i) => {
    if (Math.abs(candidate - position) < Math.abs(positions[best] - position)) best = i;
  });
  return best;
}
