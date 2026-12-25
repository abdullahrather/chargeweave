"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { api } from "./api/client";
import { lines, localeOfForm, reach, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { roleOfKey } from "./roles";
import { send } from "./send";
import { authorization, signInFirst } from "./session";

export async function createOrganisation(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const values = { name: text(form, "name") };
  const { data, refused } = await send(
    lang,
    `/${lang}/organisations`,
    (headers) => api.POST("/organisations", { headers, body: values }),
    values,
  );
  if (!data) return refused ?? {};
  redirect(organisationPath(lang, data.id, "stations"));
}

export async function renameOrganisation(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const values = { name: text(form, "name") };
  const { refused } = await send(
    lang,
    organisationPath(lang, id, "settings"),
    (headers) =>
      api.PATCH("/organisations/{organisation_id}", { headers, params: { path: { organisation_id: id } }, body: values }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values };
}

export async function setInvoiceDetails(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const values = { name: text(form, "name"), address: lines(form, "address"), tax_number: text(form, "tax_number"), prefix: text(form, "prefix").trim() };
  const { refused } = await send(
    lang,
    organisationPath(lang, id, "settings"),
    (headers) => api.PUT("/organisations/{organisation_id}/invoice-details", { headers, params: { path: { organisation_id: id } }, body: values }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values };
}

export async function acceptUnknownCards(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const body = { accept_unknown_cards: text(form, "accept") === "yes" };
  const { refused } = await send(lang, organisationPath(lang, id, "settings"), (headers) =>
    api.PATCH("/organisations/{organisation_id}", { headers, params: { path: { organisation_id: id } }, body }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function forgetDrivers(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const body = { forget_drivers_after: Number(text(form, "months")) || null };
  const { refused } = await send(lang, organisationPath(lang, id, "settings"), (headers) =>
    api.PATCH("/organisations/{organisation_id}", { headers, params: { path: { organisation_id: id } }, body }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function invite(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const values = { email: text(form, "email"), role: text(form, "role") };
  const { refused } = await send(
    lang,
    organisationPath(lang, id, "members"),
    (headers) =>
      api.POST("/organisations/{organisation_id}/invitations", {
        headers,
        params: { path: { organisation_id: id } },
        body: { email: values.email, ...roleOfKey(values.role) },
      }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values: { email: values.email } };
}

export async function revokeInvitation(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const path = { organisation_id: id, invitation_id: text(form, "invitation") };
  const { refused } = await send(lang, organisationPath(lang, id, "members"), (headers) =>
    api.DELETE("/organisations/{organisation_id}/invitations/{invitation_id}", { headers, params: { path } }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function setRole(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const path = { organisation_id: id, user_id: text(form, "user") };
  const { refused } = await send(lang, organisationPath(lang, id, "members"), (headers) =>
    api.PATCH("/organisations/{organisation_id}/members/{user_id}", {
      headers,
      params: { path },
      body: roleOfKey(text(form, "role")),
    }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function removeMember(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const path = { organisation_id: id, user_id: text(form, "user") };
  const { refused } = await send(lang, organisationPath(lang, id, "members"), (headers) =>
    api.DELETE("/organisations/{organisation_id}/members/{user_id}", { headers, params: { path } }),
  );
  if (refused) return refused;
  if (text(form, "leaving")) redirect(`/${lang}/organisations`);
  refresh();
  return { done: true };
}

export async function acceptInvitation(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const t = getDictionary(lang);
  const token = text(form, "token");
  const back = `/${lang}/invitation?token=${encodeURIComponent(token)}`;
  const headers = await authorization(lang, back);
  const result = await reach(() => api.POST("/invitations/accept", { headers, body: { token } }));
  if (!result) return { error: t.errors.generic };
  const { data, response } = result;
  if (data) redirect(organisationPath(lang, data.id, "stations"));
  if (response.status === 401) signInFirst(lang, back);
  if (response.status === 403) return { error: t.invitation.wrongAccount };
  if (response.status === 400 || response.status === 422) return { error: t.invitation.failed };
  return { error: t.errors.generic };
}
