import "server-only";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { dataOf, organisationPath } from "./organisations";
import { authorization } from "./session";

export const SITES_PAGE = 50;
export const BILLS_PAGE = 50;

/** Which of a partner's places. */
export type PlaceKey = { partner_id: string; country_code: string; party_id: string; id: string };

export async function listPartnerSites(lang: Locale, id: string, query: { search: string; offset: number }) {
  const back = organisationPath(lang, id, "sessions/partners/sites");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id }, query: { ...query, limit: SITES_PAGE } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/partner-sites", options));
}

export async function getPartnerSite(lang: Locale, id: string, { partner_id, ...query }: PlaceKey) {
  const back = organisationPath(lang, id, "sessions/partners/sites");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id, partner_id }, query } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/partners/{partner_id}/site", options));
}

export async function listPartnerSessions(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "sessions/partners");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/partner-sessions", options));
}

export async function listPartnerBills(lang: Locale, id: string, query: { wrong: boolean; before?: string }) {
  const back = organisationPath(lang, id, "sessions/partners");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id }, query: { ...query, limit: BILLS_PAGE } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/partner-bills", options));
}
