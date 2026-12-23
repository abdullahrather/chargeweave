import "server-only";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { dataOf, organisationPath } from "./organisations";
import { authorization } from "./session";

export async function listBulkCommands(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "stations/bulk");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/bulk-commands", options));
}

export async function getBulkCommand(lang: Locale, id: string, bulk: string) {
  const back = organisationPath(lang, id, `stations/bulk/${encodeURIComponent(bulk)}`);
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id, bulk_id: bulk } } };
  const [command, stations] = await Promise.all([
    api.GET("/organisations/{organisation_id}/bulk-commands/{bulk_id}", options),
    api.GET("/organisations/{organisation_id}/bulk-commands/{bulk_id}/stations", options),
  ]);
  return { bulk: dataOf(lang, back, command), stations: dataOf(lang, back, stations) };
}
