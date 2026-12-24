/** The next moment a clock here shows the time, such as "07:30"; null if that isn't one. */
export function nextTime(time: string, now: Date): Date | null {
  const found = /^([01]\d|2[0-3]):([0-5]\d)$/.exec(time);
  if (!found) return null;
  const next = new Date(now);
  next.setHours(Number(found[1]), Number(found[2]), 0, 0);
  if (next <= now) next.setDate(next.getDate() + 1);
  return next;
}

/** What a clock here shows then, for a field with a time. */
export function timeHere(at: Date): string {
  return [at.getHours(), at.getMinutes()].map((part) => String(part).padStart(2, "0")).join(":");
}
