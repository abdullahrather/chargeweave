import "server-only";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { dataOf, organisationPath } from "./organisations";
import { authorization } from "./session";

/** The exchange prices of today and, once they are published, tomorrow. */
export async function listPrices(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "prices");
  return dataOf(lang, back, await api.GET("/prices", { headers: await authorization(lang, back) }));
}
