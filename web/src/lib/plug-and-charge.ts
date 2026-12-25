import "server-only";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { dataOf, organisationPath } from "./organisations";
import { authorization } from "./session";

/** The root of the organisation, if it is turned on, and the certificates of its stations. */
export async function getPlugAndCharge(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "stations/plug-and-charge");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/plug-and-charge", options));
}
