import "server-only";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { dataOf, organisationPath } from "./organisations";
import { authorization } from "./session";

const optionsFor = async (lang: Locale, id: string) => {
  const back = organisationPath(lang, id, "settings/roaming");
  return { back, options: { headers: await authorization(lang, back), params: { path: { organisation_id: id } } } };
};

export async function getRoaming(lang: Locale, id: string) {
  const { back, options } = await optionsFor(lang, id);
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/roaming", options));
}

export async function listPartners(lang: Locale, id: string) {
  const { back, options } = await optionsFor(lang, id);
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/partners", options));
}
