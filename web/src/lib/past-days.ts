/** The last days of the German calendar, yesterday first, such as "2027-01-08". */
export function pastDays(now: Date, count: number): string[] {
  const today = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Berlin", dateStyle: "short" }).format(now);
  const noon = Date.parse(`${today}T12:00:00Z`);
  return Array.from({ length: count }, (_, number) => new Date(noon - (number + 1) * 86_400_000).toISOString().slice(0, 10));
}

/** A whole number from an address, or nothing if it isn't one within these bounds. */
export function wholeNumber(value: string | string[] | undefined, least: number, most: number): number | undefined {
  const found = typeof value === "string" && /^\d{1,6}$/.test(value) ? Number(value) : undefined;
  return found !== undefined && found >= least && found <= most ? found : undefined;
}
