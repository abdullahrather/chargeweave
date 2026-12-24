"use server";

import { refresh } from "next/cache";
import { api, type Site } from "./api/client";
import { localeOfForm, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

function organisationOf(form: FormData) {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  return { lang, back: organisationPath(lang, id, "settings/roaming"), path: { organisation_id: id } };
}

export async function setRoaming(_: FormState, form: FormData): Promise<FormState> {
  const { lang, back, path } = organisationOf(form);
  const body = { country: text(form, "country").trim(), party: text(form, "party").trim() };
  const { refused } = await send(lang, back, (headers) => api.PUT("/organisations/{organisation_id}/roaming", { headers, params: { path }, body }), body);
  if (refused) return refused;
  refresh();
  return { done: true };
}

/** What a partner has to be told. The token is there only once. */
export type InvitationState = FormState & { invitation?: { name: string; url: string; token: string } };

export async function invitePartner(_: InvitationState, form: FormData): Promise<InvitationState> {
  const { lang, back, path } = organisationOf(form);
  const body = { name: text(form, "name") };
  const { data, refused } = await send(lang, back, (headers) => api.POST("/organisations/{organisation_id}/partners", { headers, params: { path }, body }), body);
  if (refused) return refused;
  refresh();
  const { partner, url, token } = data!;
  return { done: true, invitation: { name: partner.name, url, token } };
}

export async function joinPartner(_: FormState, form: FormData): Promise<FormState> {
  const { lang, back, path } = organisationOf(form);
  const shown = { name: text(form, "name"), url: text(form, "url").trim() };
  const body = { ...shown, token: text(form, "token").trim() };
  // The token isn't sent back, like a password.
  const { refused } = await send(lang, back, (headers) => api.POST("/organisations/{organisation_id}/partners/join", { headers, params: { path }, body }), shown);
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function endPartner(_: FormState, form: FormData): Promise<FormState> {
  const { lang, back, path } = organisationOf(form);
  const { refused } = await send(lang, back, (headers) =>
    api.DELETE("/organisations/{organisation_id}/partners/{partner_id}", { headers, params: { path: { ...path, partner_id: text(form, "partner") } } }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

/** Shows a site to partners, by the address they need, or stops that. */
export async function shareSite(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const path = { organisation_id: text(form, "organisation"), site_id: text(form, "site") };
  const values = { street: text(form, "street"), postal_code: text(form, "postal_code"), city: text(form, "city"), country: text(form, "country") };
  // The API says no to any other country.
  const address = form.has("stop") ? null : { ...values, country: values.country as NonNullable<Site["roaming"]>["country"] };
  const { refused } = await send(
    lang,
    organisationPath(lang, path.organisation_id, `sites/${path.site_id}`),
    (headers) => api.PUT("/organisations/{organisation_id}/sites/{site_id}/roaming", { headers, params: { path }, body: { address } }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values };
}
