"use server";

import { refresh } from "next/cache";
import { api } from "./api/client";
import { localeOfForm, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { roleOfKey } from "./roles";
import { send } from "./send";

export type NewKeyState = FormState & { made?: { name: string; key: string } };

export async function addApiKey(_: NewKeyState, form: FormData): Promise<NewKeyState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const values = { name: text(form, "name"), role: text(form, "role"), days: text(form, "days") };
  const { data, refused } = await send(
    lang,
    organisationPath(lang, id, "settings/api-keys"),
    (headers) =>
      api.POST("/organisations/{organisation_id}/api-keys", {
        headers,
        params: { path: { organisation_id: id } },
        body: { name: values.name, days: Number(values.days), ...roleOfKey(values.role) },
      }),
    values,
  );
  if (!data) return refused ?? {};
  refresh();
  return { done: true, made: { name: data.name, key: data.key } };
}

export async function deleteApiKey(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, key] = ["organisation", "key"].map((field) => text(form, field));
  const { refused } = await send(lang, organisationPath(lang, organisation, "settings/api-keys"), (headers) =>
    api.DELETE("/organisations/{organisation_id}/api-keys/{key_id}", { headers, params: { path: { organisation_id: organisation, key_id: key } } }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}
