"use server";

import { refresh } from "next/cache";
import { getDictionary } from "@/i18n/dictionaries";
import { api } from "./api/client";
import { lines, localeOfForm, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { readNumber } from "./price-drafts";
import { send } from "./send";

function place(form: FormData) {
  const lang = localeOfForm(form);
  const [id, site] = [text(form, "organisation"), text(form, "site")];
  return { lang, back: organisationPath(lang, id, `sites/${site}`), path: { organisation_id: id, site_id: site } };
}

export async function setAgreement(_: FormState, form: FormData): Promise<FormState> {
  const { lang, back, path } = place(form);
  const values = { name: text(form, "name"), address: lines(form, "address"), percent: text(form, "percent"), per_kwh: text(form, "per_kwh") };
  // The API says no to less than nothing.
  const [percent, per_kwh] = [readNumber(values.percent || "0") ?? -1, readNumber(values.per_kwh || "0") ?? -1];
  if (percent === 0 && per_kwh === 0) {
    const { required } = getDictionary(lang).reasons;
    return { fields: { percent: required }, values };
  }
  const { refused } = await send(
    lang,
    back,
    (headers) => api.PUT("/organisations/{organisation_id}/sites/{site_id}/agreement", { headers, params: { path }, body: { ...values, percent, per_kwh } }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values };
}

export async function deleteAgreement(_: FormState, form: FormData): Promise<FormState> {
  const { lang, back, path } = place(form);
  const { refused } = await send(lang, back, (headers) => api.DELETE("/organisations/{organisation_id}/sites/{site_id}/agreement", { headers, params: { path } }));
  if (refused) return refused;
  refresh();
  return { done: true };
}
