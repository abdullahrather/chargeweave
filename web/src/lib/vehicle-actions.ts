"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { api, type Timetable } from "./api/client";
import { localeOfForm, readLimit, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

/** Adds a vehicle, or changes the one the form is for. */
export async function saveVehicle(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const vehicle = text(form, "vehicle");
  const values = Object.fromEntries(["name", "plate", "battery_kwh", "keeps_percent", "site_id"].map((name) => [name, text(form, name)]));
  const [battery, keeps] = [readLimit(values.battery_kwh), readLimit(values.keeps_percent)];
  const { invalid } = getDictionary(lang).reasons;
  if (battery === undefined) return { fields: { battery_kwh: invalid }, values };
  if (keeps === undefined) return { fields: { keeps_percent: invalid }, values };
  const body = { name: values.name, plate: values.plate.trim() || null, battery_kwh: battery, keeps_percent: keeps, site_id: values.site_id || null };
  const { refused } = await send(
    lang,
    organisationPath(lang, id, vehicle ? `vehicles/${encodeURIComponent(vehicle)}` : "vehicles"),
    (headers) =>
      vehicle
        ? api.PUT("/organisations/{organisation_id}/vehicles/{vehicle_id}", {
            headers,
            params: { path: { organisation_id: id, vehicle_id: vehicle } },
            body,
          })
        : api.POST("/organisations/{organisation_id}/vehicles", { headers, params: { path: { organisation_id: id } }, body }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values: { name: values.name } };
}

/** Sets the whole timetable, or takes it away. */
export async function setTimetable(
  _: FormState,
  { lang, organisation, vehicle, timetable }: { lang: Locale; organisation: string; vehicle: string; timetable: Timetable | null },
): Promise<FormState> {
  const { refused } = await send(lang, organisationPath(lang, organisation, `vehicles/${encodeURIComponent(vehicle)}`), (headers) =>
    api.PUT("/organisations/{organisation_id}/vehicles/{vehicle_id}/timetable", {
      headers,
      params: { path: { organisation_id: organisation, vehicle_id: vehicle } },
      body: { timetable },
    }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function deleteVehicle(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const path = { organisation_id: id, vehicle_id: text(form, "vehicle") };
  const { refused } = await send(lang, organisationPath(lang, id, "vehicles"), (headers) =>
    api.DELETE("/organisations/{organisation_id}/vehicles/{vehicle_id}", { headers, params: { path } }),
  );
  if (refused) return refused;
  redirect(organisationPath(lang, id, "vehicles"));
}
