import "server-only";
import { cache } from "react";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { dataOf, getOrganisation, organisationPath } from "./organisations";
import { authorization } from "./session";

// What the pages about sites, stations and charging sessions read.

/** Where the organisation's chargers connect. They add their identity to it themselves, or it is added by hand. */
export function gatewayAddress(organisation: string): string {
  const base = process.env.GATEWAY_URL ?? "ws://localhost:8401";
  return `${base.replace(/\/+$/, "")}/ocpp/${organisation}`;
}

/** Whether the signed-in person may change sites and stations. */
export async function mayOperate(lang: Locale, organisation: string): Promise<boolean> {
  return ["owner", "operator"].includes((await getOrganisation(lang, organisation)).role);
}

/** Technicians too: tickets, commands and what the stations say. */
export async function mayWork(lang: Locale, organisation: string): Promise<boolean> {
  return (await getOrganisation(lang, organisation)).role !== "viewer";
}

export const listSites = cache(async (lang: Locale, id: string) => {
  const back = organisationPath(lang, id, "stations");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/sites", options));
});

export const getSite = cache(async (lang: Locale, id: string, site: string) => {
  const back = organisationPath(lang, id, `sites/${encodeURIComponent(site)}`);
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id, site_id: site } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/sites/{site_id}", options));
});

export async function listCircuits(lang: Locale, id: string, site: string) {
  const back = organisationPath(lang, id, `sites/${encodeURIComponent(site)}/circuits`);
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id, site_id: site } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/sites/{site_id}/circuits", options));
}

export async function listBatteries(lang: Locale, id: string, site: string) {
  const back = organisationPath(lang, id, `sites/${encodeURIComponent(site)}/circuits`);
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id, site_id: site } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/sites/{site_id}/batteries", options));
}

export async function getSitePower(lang: Locale, id: string, site: string) {
  const back = organisationPath(lang, id, `sites/${encodeURIComponent(site)}/circuits`);
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id, site_id: site } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/sites/{site_id}/power", options));
}

type WhatIfQuery = { day: string; amps?: number; battery_kwh?: number; battery_kw?: number };

/** A past day once more, or nothing if its prices aren't known. */
export async function getWhatIf(lang: Locale, id: string, site: string, query: WhatIfQuery) {
  const back = organisationPath(lang, id, `sites/${encodeURIComponent(site)}/what-if`);
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id, site_id: site }, query } };
  const answer = await api.GET("/organisations/{organisation_id}/sites/{site_id}/what-if", options);
  return answer.response.status === 409 ? undefined : dataOf(lang, back, answer);
}

/** All stations, or those at some sites. */
export async function listStations(lang: Locale, id: string, sites?: string[]) {
  const back = organisationPath(lang, id, "stations");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id }, query: { site_id: sites } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/stations", options));
}

export const getStation = cache(async (lang: Locale, id: string, station: string) => {
  const back = organisationPath(lang, id, `stations/${encodeURIComponent(station)}`);
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id, station_id: station } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/stations/{station_id}", options));
});

export const MESSAGES_PAGE = 50;

type MessageQuery = { action?: string; from_station?: boolean; session_id?: string; before?: string };

export async function listMessages(lang: Locale, id: string, station: string, query: MessageQuery) {
  const back = organisationPath(lang, id, `stations/${encodeURIComponent(station)}/messages`);
  const options = {
    headers: await authorization(lang, back),
    params: { path: { organisation_id: id, station_id: station }, query: { ...query, limit: MESSAGES_PAGE } },
  };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/stations/{station_id}/messages", options));
}

const sessionOptions = async (lang: Locale, id: string, session: string) => {
  const back = organisationPath(lang, id, `sessions/${encodeURIComponent(session)}`);
  return { back, options: { headers: await authorization(lang, back), params: { path: { organisation_id: id, session_id: session } } } };
};

export const getSession = cache(async (lang: Locale, id: string, session: string) => {
  const { back, options } = await sessionOptions(lang, id, session);
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/charging-sessions/{session_id}", options));
});

export async function getSessionCosts(lang: Locale, id: string, session: string) {
  const { back, options } = await sessionOptions(lang, id, session);
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/charging-sessions/{session_id}/costs", options));
}

export async function listReadings(lang: Locale, id: string, session: string) {
  const { back, options } = await sessionOptions(lang, id, session);
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/charging-sessions/{session_id}/readings", options));
}

export async function listPowerReasons(lang: Locale, id: string, session: string) {
  const { back, options } = await sessionOptions(lang, id, session);
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/charging-sessions/{session_id}/reasons", options));
}

type SessionQuery = { site_id?: string; station_id?: string; vehicle_id?: string; ongoing?: boolean; before?: string; limit?: number };

export async function listSessions(lang: Locale, id: string, query: SessionQuery) {
  const back = organisationPath(lang, id, "sessions");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id }, query } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/charging-sessions", options));
}

/** All sessions that go on at a site right now, however many. */
export async function listOngoing(lang: Locale, id: string, site: string) {
  const all: Awaited<ReturnType<typeof listSessions>> = [];
  for (;;) {
    const page = await listSessions(lang, id, { site_id: site, ongoing: true, before: all.at(-1)?.id, limit: 100 });
    all.push(...page);
    if (page.length < 100) return all;
  }
}

/** The charging points that are kept for a card right now. */
export async function listReservations(lang: Locale, id: string, query: { site_id?: string; station_id?: string; vehicle_id?: string }) {
  const back = organisationPath(lang, id, "stations");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id }, query } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/reservations", options));
}
