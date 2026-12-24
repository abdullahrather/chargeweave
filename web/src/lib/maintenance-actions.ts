"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { api } from "./api/client";
import { localeOfForm, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

/** The form sends moments, because only the browser knows the visitor's time zone. */
export async function planMaintenance(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const values = Object.fromEntries(["place", "begins", "ends", "reason"].map((name) => [name, text(form, name)]));
  // Where it is: "station:…" or "site:…".
  const [kind, place] = values.place.split(":");
  const { refused } = await send(
    lang,
    organisationPath(lang, id, "stations/uptime/plan"),
    (headers) =>
      api.POST("/organisations/{organisation_id}/maintenance", {
        headers,
        params: { path: { organisation_id: id } },
        body: { [`${kind}_id`]: place, begins_at: text(form, "begins_at") || null, ends_at: text(form, "ends_at"), reason: values.reason },
      }),
    values,
  );
  if (refused?.fields) return { ...refused, fields: { begins: refused.fields.begins_at, ends: refused.fields.ends_at, reason: refused.fields.reason } };
  if (refused) return refused;
  redirect(organisationPath(lang, id, "stations/uptime"));
}

export async function endMaintenance(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const { refused } = await send(lang, organisationPath(lang, id, "stations/uptime"), (headers) =>
    api.DELETE("/organisations/{organisation_id}/maintenance/{maintenance_id}", {
      headers,
      params: { path: { organisation_id: id, maintenance_id: text(form, "maintenance") } },
    }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}
