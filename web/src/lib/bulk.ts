import "server-only";
import type { Locale } from "@/i18n/locales";
import type { CommandStatus } from "./api/client";
import { api } from "./api/client";
import { dataOf, organisationPath } from "./organisations";
import { authorization } from "./session";

export async function listBulkCommands(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "stations/bulk");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/bulk-commands", options));
}

export const BULK_PAGE = 100;

/** How far it is, and a page of its stations: all, or those with one of the statuses. */
export async function getBulkCommand(lang: Locale, id: string, bulk: string, { status, after }: { status?: CommandStatus[]; after?: string }) {
  const back = organisationPath(lang, id, `stations/bulk/${encodeURIComponent(bulk)}`);
  const headers = await authorization(lang, back);
  const path = { organisation_id: id, bulk_id: bulk };
  const [command, stations] = await Promise.all([
    api.GET("/organisations/{organisation_id}/bulk-commands/{bulk_id}", { headers, params: { path } }),
    api.GET("/organisations/{organisation_id}/bulk-commands/{bulk_id}/stations", { headers, params: { path, query: { status, after, limit: BULK_PAGE } } }),
  ]);
  return { bulk: dataOf(lang, back, command), stations: dataOf(lang, back, stations) };
}
