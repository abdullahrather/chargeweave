import type { Lookup } from "./api/client";

/** Where a person sees what the assistant looked up. */
export type Source = { operation: string; page?: string; about?: string };

type Asked = (name: string) => string | undefined;

// The pages, with what the assistant asked for. Without one, the text alone says what it was.
const PAGES: Record<string, (id: Asked, value: Asked) => string | undefined> = {
  listSites: () => "stations",
  listStations: () => "stations",
  getStation: (id) => at`stations/${id("station_id")}`,
  listStationSettings: (id) => at`stations/${id("station_id")}`,
  listMessages: (id, value) => withQuery(at`stations/${id("station_id")}/messages`, { action: value("action"), session: id("session_id") }),
  listFirmware: () => "stations/firmware",
  getUsage: (id, value) => withQuery("analytics", { first: value("first"), last: value("last"), step: value("step"), site: id("site_id") }),
  getForecast: (id) => at`analytics/forecast/${id("site_id")}`,
  planGrowth: (id, value) => withQuery(at`analytics/growth/${id("site_id")}`, { growth: value("growth"), patience: value("patience"), points: value("points") }),
  getUptime: (_, value) => withQuery("stations/uptime", { month: value("month") }),
  getSiteUptime: (id, value) => withQuery(at`stations/uptime/${id("site_id")}`, { month: value("month") }),
  listDowntimes: (id, value) => withQuery(at`stations/${id("station_id")}/uptime`, { month: value("month") }),
  listMaintenance: (_, value) => withQuery("stations/uptime", { month: value("month") }),
  listAlarms: (_, value) => (value("open") === "false" ? "alarms?show=over" : "alarms"),
  listTickets: (_, value) => (value("done") === "true" ? "tickets?show=done" : "tickets"),
  getTicket: (id) => at`tickets/${id("ticket_id")}`,
  listChargingSessions: () => "sessions",
  getChargingSession: (id) => at`sessions/${id("session_id")}`,
  listPowerReasons: (id) => at`sessions/${id("session_id")}`,
  getSessionCosts: (id) => at`sessions/${id("session_id")}`,
  getSitePower: (id) => at`sites/${id("site_id")}`,
  getReadiness: (id) => at`departures/${id("site_id")}`,
  listVehicles: () => "vehicles",
  listRevenue: (_, value) => withQuery("revenue", { year: value("year") }),
  listPriceLists: () => "price-lists",
};

const ID = /^[\da-f]{8}(-[\da-f]{4}){3}-[\da-f]{12}$/i;

/** An AI model has written the arguments, so nothing but IDs gets into a path. */
export function sourceOf({ operation, arguments: given }: Lookup): Source {
  const value: Asked = (name) => (["string", "number", "boolean"].includes(typeof given[name]) ? String(given[name]) : undefined);
  const id: Asked = (name) => (ID.test(value(name) ?? "") ? value(name) : undefined);
  const about = id("station_id") ?? id("site_id");
  return { operation, page: Object.hasOwn(PAGES, operation) ? PAGES[operation](id, value) : undefined, about };
}

/** The sources without those that look the same. */
export function sourcesOf(lookups: Lookup[]): Source[] {
  const seen = new Map(lookups.map(sourceOf).map((source) => [`${source.operation} ${source.page} ${source.about}`, source]));
  return [...seen.values()];
}

function at([before, after]: TemplateStringsArray, id: string | undefined): string | undefined {
  return id && `${before}${id}${after}`;
}

function withQuery(page: string | undefined, values: Record<string, string | undefined>): string | undefined {
  const given = Object.entries(values).filter((pair): pair is [string, string] => pair[1] !== undefined);
  return page && (given.length > 0 ? `${page}?${new URLSearchParams(given)}` : page);
}
