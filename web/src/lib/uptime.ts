import "server-only";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { passOn } from "./files";
import { dataOf, organisationPath } from "./organisations";
import { authorization, sessionToken } from "./session";

async function asked(lang: Locale, id: string, path: string, month: string) {
  const back = organisationPath(lang, id, `${path}?month=${month}`);
  return { back, headers: await authorization(lang, back) };
}

export async function getUptime(lang: Locale, id: string, month: string) {
  const { back, headers } = await asked(lang, id, "stations/uptime", month);
  const params = { path: { organisation_id: id }, query: { month } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/uptime", { headers, params }));
}

export async function getSiteUptime(lang: Locale, id: string, site: string, month: string) {
  const { back, headers } = await asked(lang, id, `stations/uptime/${encodeURIComponent(site)}`, month);
  const params = { path: { organisation_id: id, site_id: site }, query: { month } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/sites/{site_id}/uptime", { headers, params }));
}

const ofStation = (station: string) => `stations/${encodeURIComponent(station)}/uptime`;

export async function getStationUptime(lang: Locale, id: string, station: string, month: string) {
  const { back, headers } = await asked(lang, id, ofStation(station), month);
  const params = { path: { organisation_id: id, station_id: station }, query: { month } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/stations/{station_id}/uptime", { headers, params }));
}

export async function listDowntimes(lang: Locale, id: string, station: string, month: string) {
  const { back, headers } = await asked(lang, id, ofStation(station), month);
  const params = { path: { organisation_id: id, station_id: station }, query: { month } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/stations/{station_id}/downtimes", { headers, params }));
}

/** What touches the month, or without one what isn't over yet. */
export async function listMaintenance(lang: Locale, id: string, month?: string) {
  const back = organisationPath(lang, id, "stations/uptime");
  const params = { path: { organisation_id: id }, query: { month } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/maintenance", { headers: await authorization(lang, back), params }));
}

export async function exportUptime(organisation: string, month: string, lines: "points" | "downtimes"): Promise<Response> {
  const token = await sessionToken();
  if (!token) return new Response(null, { status: 401 });
  const { response } = await api.GET("/organisations/{organisation_id}/uptime/export", {
    headers: { Authorization: `Bearer ${token}` },
    params: { path: { organisation_id: organisation }, query: { month, lines } },
    parseAs: "stream",
  });
  return passOn(response);
}
