"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { api, type Command, type CommandStatus } from "./api/client";
import { localeOfForm, text, type FormState } from "./form-state";
import { getDictionary } from "@/i18n/dictionaries";
import { defaultLocale, hasLocale } from "@/i18n/locales";
import { PLUGS } from "./guest-map";
import { readPosition } from "./map";
import { organisationPath } from "./organisations";
import { readNumber } from "./price-drafts";
import { send } from "./send";
import type { Plan } from "./site-plan";

export type AddedStation = { id: string; name: string; identity: string; password: string };
export type StationForm = FormState & { added?: AddedStation };
export type PasswordForm = FormState & { password?: string };

export async function saveSite(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const site = text(form, "site");
  const values = { name: text(form, "name"), address: text(form, "address"), position: text(form, "position") };
  const position = readPosition(values.position);
  if (values.position.trim() && !position) return { fields: { position: getDictionary(lang).map.wrongPosition }, values };
  const body = { ...values, position };
  const page = site ? `sites/${encodeURIComponent(site)}` : "sites/new";
  const { refused } = await send(
    lang,
    organisationPath(lang, id, page),
    (headers) =>
      site
        ? api.PATCH("/organisations/{organisation_id}/sites/{site_id}", {
            headers,
            params: { path: { organisation_id: id, site_id: site } },
            body,
          })
        : api.POST("/organisations/{organisation_id}/sites", { headers, params: { path: { organisation_id: id } }, body }),
    values,
  );
  if (refused) return refused;
  if (!site) redirect(organisationPath(lang, id, "stations"));
  refresh();
  return { done: true, values };
}

export async function deleteSite(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const path = { organisation_id: id, site_id: text(form, "site") };
  const { refused } = await send(lang, organisationPath(lang, id, "stations"), (headers) =>
    api.DELETE("/organisations/{organisation_id}/sites/{site_id}", { headers, params: { path } }),
  );
  if (refused) return refused;
  redirect(organisationPath(lang, id, "stations"));
}

/** Saves the plan of a site and goes back to it. Gives back what went wrong. */
export async function arrangeSite(lang: string, id: string, site: string, plan: Plan): Promise<string | undefined> {
  const locale = hasLocale(lang) ? lang : defaultLocale;
  const page = organisationPath(locale, id, `sites/${encodeURIComponent(site)}/plan`);
  const stations = Object.entries(plan).map(([station_id, spot]) => ({ station_id, ...spot }));
  const { refused } = await send(locale, page, (headers) =>
    api.PUT("/organisations/{organisation_id}/sites/{site_id}/plan", {
      headers,
      params: { path: { organisation_id: id, site_id: site } },
      body: { stations },
    }),
  );
  if (refused) return refused.error ?? getDictionary(locale).errors.generic;
  redirect(page);
}

export async function addStation(_: StationForm, form: FormData): Promise<StationForm> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const site = text(form, "site");
  const body = { name: text(form, "name"), identity: text(form, "identity") };
  const { data, refused } = await send(
    lang,
    organisationPath(lang, id, `sites/${encodeURIComponent(site)}/new-station`),
    (headers) =>
      api.POST("/organisations/{organisation_id}/sites/{site_id}/stations", {
        headers,
        params: { path: { organisation_id: id, site_id: site } },
        body,
      }),
    body,
  );
  if (!data) return refused ?? {};
  return { done: true, added: { id: data.id, name: data.name, identity: data.identity, password: data.password } };
}

export async function renameStation(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const { back, path } = stationOf(form);
  const body = { name: text(form, "name") };
  const { refused } = await send(
    lang,
    back,
    (headers) => api.PATCH("/organisations/{organisation_id}/stations/{station_id}", { headers, params: { path }, body }),
    body,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values: body };
}

/** What the charging points have for cars. Without a plug: nothing is said about it. */
export async function setOutlet(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const { back, path } = stationOf(form);
  const values = { plug: text(form, "plug"), kilowatts: text(form, "kilowatts") };
  const plug = PLUGS.find((plug) => plug === values.plug);
  const { refused } = await send(
    lang,
    back,
    (headers) =>
      api.PUT("/organisations/{organisation_id}/stations/{station_id}/outlet", {
        headers,
        params: { path },
        body: { outlet: plug ? { plug, kilowatts: readNumber(values.kilowatts) ?? 0 } : null },
      }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values };
}

export async function replacePassword(_: PasswordForm, form: FormData): Promise<PasswordForm> {
  const lang = localeOfForm(form);
  const { back, path } = stationOf(form);
  const { data, refused } = await send(lang, back, (headers) =>
    api.POST("/organisations/{organisation_id}/stations/{station_id}/password", { headers, params: { path } }),
  );
  if (!data) return refused ?? {};
  refresh();
  return { done: true, password: data.password };
}

export async function deleteStation(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const { back, path } = stationOf(form);
  const { refused } = await send(lang, back, (headers) =>
    api.DELETE("/organisations/{organisation_id}/stations/{station_id}", { headers, params: { path } }),
  );
  if (refused) return refused;
  redirect(organisationPath(lang, path.organisation_id, "stations"));
}

function stationOf(form: FormData) {
  const path = { organisation_id: text(form, "organisation"), station_id: text(form, "station") };
  return { path, back: stationPath(localeOfForm(form), path.organisation_id, path.station_id) };
}

function stationPath(lang: string, organisation: string, station: string): string {
  return organisationPath(hasLocale(lang) ? lang : defaultLocale, organisation, `stations/${encodeURIComponent(station)}`);
}

export type Target = { lang: string; organisation: string; station: string };
export type Told = { id: string; status: CommandStatus; answer: string | null; message?: string | null } | { error: string };

/** Gives a station a command. What becomes of it is asked for with commandResult. */
export async function tellStation(target: Target, command: Command): Promise<Told> {
  const lang = hasLocale(target.lang) ? target.lang : defaultLocale;
  const path = { organisation_id: target.organisation, station_id: target.station };
  const { data, refused } = await send(lang, stationPath(lang, target.organisation, target.station), (headers) =>
    api.POST("/organisations/{organisation_id}/stations/{station_id}/commands", { headers, params: { path }, body: command }),
  );
  return toldOf(data, refused);
}

/** Has a charging point kept for a card. */
export async function reserve(target: Target, body: { evse: number; card_id: string; until: string }): Promise<Told> {
  const lang = hasLocale(target.lang) ? target.lang : defaultLocale;
  const path = { organisation_id: target.organisation, station_id: target.station };
  const { data, refused } = await send(lang, stationPath(lang, target.organisation, target.station), (headers) =>
    api.POST("/organisations/{organisation_id}/stations/{station_id}/reservations", { headers, params: { path }, body }),
  );
  return toldOf(data, refused);
}

export async function cancelReservation(target: Target, id: string): Promise<Told> {
  const lang = hasLocale(target.lang) ? target.lang : defaultLocale;
  const path = { organisation_id: target.organisation, reservation_id: id };
  const { data, refused } = await send(lang, stationPath(lang, target.organisation, target.station), (headers) =>
    api.POST("/organisations/{organisation_id}/reservations/{reservation_id}/cancel", { headers, params: { path } }),
  );
  return toldOf(data, refused);
}

export async function commandResult(target: Target, id: string): Promise<Told> {
  const lang = hasLocale(target.lang) ? target.lang : defaultLocale;
  const path = { organisation_id: target.organisation, station_id: target.station, command_id: id };
  const { data, refused } = await send(lang, stationPath(lang, target.organisation, target.station), (headers) =>
    api.GET("/organisations/{organisation_id}/stations/{station_id}/commands/{command_id}", { headers, params: { path } }),
  );
  return toldOf(data, refused);
}

function toldOf(data: { id: string; status: CommandStatus; answer: string | null } | undefined, refused?: FormState): Told {
  return data ? { id: data.id, status: data.status, answer: data.answer } : { error: refused?.error ?? Object.values(refused?.fields ?? {})[0] ?? "" };
}
