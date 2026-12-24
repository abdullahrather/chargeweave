import "server-only";
import { cache } from "react";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { dataOf, organisationPath } from "./organisations";
import { authorization } from "./session";

export async function listPriceLists(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "price-lists");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/price-lists", options));
}

export const getPriceList = cache(async (lang: Locale, id: string, list: string) => {
  const back = organisationPath(lang, id, `price-lists/${encodeURIComponent(list)}`);
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id, price_list_id: list } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/price-lists/{price_list_id}", options));
});
