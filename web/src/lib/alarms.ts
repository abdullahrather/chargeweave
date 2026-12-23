import "server-only";
import { cache } from "react";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { dataOf, organisationPath } from "./organisations";
import { authorization } from "./session";

export const ALARMS_PAGE = 50;

const optionsFor = async (lang: Locale, id: string) => {
  const back = organisationPath(lang, id, "alarms");
  return { back, headers: await authorization(lang, back), path: { organisation_id: id } };
};

export async function listAlarms(lang: Locale, id: string, query: { open: boolean; before?: string }) {
  const { back, headers, path } = await optionsFor(lang, id);
  const params = { path, query: { ...query, limit: ALARMS_PAGE } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/alarms", { headers, params }));
}

export const countAlarms = cache(async (lang: Locale, id: string) => {
  const { back, headers, path } = await optionsFor(lang, id);
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/alarms/count", { headers, params: { path } }));
});

export async function getAlarmSettings(lang: Locale, id: string) {
  const { back, headers, path } = await optionsFor(lang, id);
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/alarm-settings", { headers, params: { path } }));
}
