"use server";

import { refresh } from "next/cache";
import { getDictionary } from "@/i18n/dictionaries";
import { api } from "./api/client";
import { localeOfForm, readLimit, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

export async function takeAlarm(_: FormState, form: FormData): Promise<FormState> {
  const { lang, id, path } = organisationOf(form);
  const { refused } = await send(lang, organisationPath(lang, id, "alarms"), (headers) =>
    api.POST("/organisations/{organisation_id}/alarms/{alarm_id}/take", {
      headers,
      params: { path: { ...path, alarm_id: text(form, "alarm") } },
    }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function emailMeAlarms(_: FormState, form: FormData): Promise<FormState> {
  const { lang, id, path } = organisationOf(form);
  const body = { email_me: text(form, "email_me") === "yes" };
  const { refused } = await send(lang, organisationPath(lang, id, "alarms"), (headers) =>
    api.PUT("/organisations/{organisation_id}/alarm-emails", { headers, params: { path }, body }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

const RULES = ["offline_minutes", "fault_minutes", "unused_days", "at_risk_minutes", "email_minutes"] as const;

export async function setAlarmRules(_: FormState, form: FormData): Promise<FormState> {
  const { lang, id, path } = organisationOf(form);
  const values = Object.fromEntries(RULES.map((name) => [name, text(form, name)]));
  const read = RULES.map((name) => [name, readLimit(values[name])] as const);
  const wrong = read.filter(([, value]) => value === undefined).map(([name]) => [name, getDictionary(lang).reasons.invalid]);
  if (wrong.length > 0) return { fields: Object.fromEntries(wrong), values };
  const body = Object.fromEntries(read) as Record<(typeof RULES)[number], number | null>;
  const { refused } = await send(
    lang,
    organisationPath(lang, id, "settings"),
    (headers) => api.PUT("/organisations/{organisation_id}/alarm-settings", { headers, params: { path }, body }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values };
}

function organisationOf(form: FormData) {
  const id = text(form, "organisation");
  return { lang: localeOfForm(form), id, path: { organisation_id: id } };
}
