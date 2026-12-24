import type { Revenue } from "./api/client";

export type Sums = {
  currency: string;
  /** What is left without the tax, in hundredths, for each month from January on. */
  months: number[];
  sites: { id: string; name: string; months: number[]; net: number }[];
  net: number;
  tax: number;
  sessions: number;
};

/** The revenue of a year for each currency. The sites that earned most come first. */
export function sumsOf(rows: Revenue[]): Sums[] {
  const found = new Map<string, Sums>();
  for (const { currency, month, site_id, site, sessions, total, tax } of rows) {
    const sums = found.get(currency) ?? { currency, months: Array<number>(12).fill(0), sites: [], net: 0, tax: 0, sessions: 0 };
    found.set(currency, sums);
    let place = sums.sites.find(({ id }) => id === site_id);
    if (!place) sums.sites.push((place = { id: site_id, name: site, months: Array<number>(12).fill(0), net: 0 }));
    const number = Number(month.slice(5)) - 1;
    const net = total - tax;
    sums.months[number] += net;
    place.months[number] += net;
    place.net += net;
    sums.net += net;
    sums.tax += tax;
    sums.sessions += sessions;
  }
  for (const { sites } of found.values()) sites.sort((one, other) => other.net - one.net);
  return [...found.values()].sort((one, other) => one.currency.localeCompare(other.currency));
}

/** Such as "2027-01", the newest first. `today` is such as "2027-01-08". */
export function lastMonths(today: string, count: number): string[] {
  const newest = Number(today.slice(0, 4)) * 12 + Number(today.slice(5, 7)) - 1;
  return Array.from({ length: count }, (_, i) => {
    const month = newest - i;
    return `${Math.floor(month / 12)}-${String((month % 12) + 1).padStart(2, "0")}`;
  });
}
