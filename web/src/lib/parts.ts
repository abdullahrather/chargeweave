import "server-only";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { dataOf, organisationPath } from "./organisations";
import { authorization } from "./session";

export const MOVEMENTS_PAGE = 50;

export async function listParts(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "tickets/parts");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/parts", options));
}

export async function listPartPlaces(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "tickets/parts");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/part-places", options));
}

export async function listPartMovements(lang: Locale, id: string, part: string, skip: number) {
  const back = organisationPath(lang, id, "tickets/parts");
  const query = { part_id: part, skip, limit: MOVEMENTS_PAGE };
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id }, query } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/part-movements", options));
}
