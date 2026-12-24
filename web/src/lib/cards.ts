import "server-only";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { dataOf, organisationPath } from "./organisations";
import { authorization } from "./session";

export const CARDS_PAGE = 50;

export async function listCards(lang: Locale, id: string, query: { search?: string; before?: string; limit?: number; at_partners?: boolean }) {
  const back = organisationPath(lang, id, "cards");
  const options = {
    headers: await authorization(lang, back),
    params: { path: { organisation_id: id }, query: { limit: CARDS_PAGE, ...query } },
  };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/cards", options));
}
