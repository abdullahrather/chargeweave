import "server-only";
import { cache } from "react";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { dataOf, organisationPath } from "./organisations";
import { authorization } from "./session";

export async function listVehicles(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "vehicles");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/vehicles", options));
}

export const getVehicle = cache(async (lang: Locale, id: string, vehicle: string) => {
  const back = organisationPath(lang, id, `vehicles/${encodeURIComponent(vehicle)}`);
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id, vehicle_id: vehicle } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/vehicles/{vehicle_id}", options));
});

/** Which vehicles of a site will have enough when they leave, by departure. */
export async function getReadiness(lang: Locale, id: string, site: string) {
  const back = organisationPath(lang, id, `departures/${encodeURIComponent(site)}`);
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id, site_id: site } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/sites/{site_id}/readiness", options));
}
