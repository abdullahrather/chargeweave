import "server-only";
import type { Locale } from "@/i18n/locales";
import { api, type FirmwareUpdate } from "./api/client";
import { dataOf, organisationPath } from "./organisations";
import { authorization } from "./session";

/** The models there are with their versions, and the last updates. */
export async function listFirmware(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "stations/firmware");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  const [models, campaigns] = await Promise.all([
    api.GET("/organisations/{organisation_id}/firmware", options),
    api.GET("/organisations/{organisation_id}/firmware-campaigns", options),
  ]);
  return { models: dataOf(lang, back, models), campaigns: dataOf(lang, back, campaigns) };
}

export const FIRMWARE_PAGE = 100;

/** How far it is, and a page of its stations: all, or those with one status. */
export async function getFirmwareCampaign(lang: Locale, id: string, campaign: string, { status, skip }: { status?: FirmwareUpdate["status"]; skip: number }) {
  const back = organisationPath(lang, id, `stations/firmware/${encodeURIComponent(campaign)}`);
  const headers = await authorization(lang, back);
  const path = { organisation_id: id, campaign_id: campaign };
  const query = { status: status && [status], skip, limit: FIRMWARE_PAGE };
  const [answer, stations] = await Promise.all([
    api.GET("/organisations/{organisation_id}/firmware-campaigns/{campaign_id}", { headers, params: { path } }),
    api.GET("/organisations/{organisation_id}/firmware-campaigns/{campaign_id}/stations", { headers, params: { path, query } }),
  ]);
  return { campaign: dataOf(lang, back, answer), stations: dataOf(lang, back, stations) };
}
