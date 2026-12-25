import "server-only";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { passOn } from "./files";
import { dataOf, organisationPath } from "./organisations";
import { authorization, sessionToken } from "./session";
import type { Period } from "./usage-days";

export async function getUsage(lang: Locale, id: string, period: Period, site?: string) {
  const back = organisationPath(lang, id, "analytics");
  const params = { path: { organisation_id: id }, query: { ...period, site_id: site } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/usage", { headers: await authorization(lang, back), params }));
}

export async function getForecast(lang: Locale, id: string, site: string) {
  const back = organisationPath(lang, id, `analytics/forecast/${encodeURIComponent(site)}`);
  const params = { path: { organisation_id: id, site_id: site } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/sites/{site_id}/forecast", { headers: await authorization(lang, back), params }));
}

export async function getGrowth(lang: Locale, id: string, site: string, query: { growth: number; patience: number; points?: number }) {
  const back = organisationPath(lang, id, `analytics/growth/${encodeURIComponent(site)}`);
  const params = { path: { organisation_id: id, site_id: site }, query };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/sites/{site_id}/growth", { headers: await authorization(lang, back), params }));
}

export async function exportUsage(organisation: string, first: string, last: string, site?: string): Promise<Response> {
  const token = await sessionToken();
  if (!token) return new Response(null, { status: 401 });
  const { response } = await api.GET("/organisations/{organisation_id}/usage/export", {
    headers: { Authorization: `Bearer ${token}` },
    params: { path: { organisation_id: organisation }, query: { first, last, site_id: site } },
    parseAs: "stream",
  });
  return passOn(response);
}
