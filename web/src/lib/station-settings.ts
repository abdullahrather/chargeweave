import "server-only";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { dataOf, organisationPath } from "./organisations";
import { authorization } from "./session";

export const modelPath = (lang: Locale, id: string, vendor: string, model: string) => organisationPath(lang, id, `stations/settings/model?${new URLSearchParams({ vendor, model })}`);

/** What the settings of each model should be, and how many stations are different. */
export async function listModelSettings(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "stations/settings");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/station-settings", options));
}

export const DIFFERENT_PAGE = 100;

export async function listDifferentStations(lang: Locale, id: string, { vendor, model, skip }: { vendor: string; model: string; skip: number }) {
  const back = modelPath(lang, id, vendor, model);
  const params = { path: { organisation_id: id }, query: { vendor, model, skip, limit: DIFFERENT_PAGE } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/station-settings/stations", { headers: await authorization(lang, back), params }));
}

export async function listStationSettings(lang: Locale, id: string, station: string) {
  const back = organisationPath(lang, id, `stations/${encodeURIComponent(station)}`);
  const params = { path: { organisation_id: id, station_id: station } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/stations/{station_id}/settings", { headers: await authorization(lang, back), params }));
}
