"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { api } from "./api/client";
import { failed, lines, localeOfForm, reach, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { roleOfKey } from "./roles";
import { send } from "./send";
import { keepStart, whyAgain } from "./sso";

/** Sends the visitor to where their organisation keeps its accounts. */
export async function startSso(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const t = getDictionary(lang);
  const values = { email: text(form, "email") };
  const result = await reach(() => api.POST("/auth/sso", { body: { ...values, locale: lang, app: false } }));
  if (!result) return { error: t.errors.generic, values };
  const { data, error, response } = result;
  if (response.status === 404 || response.status === 503) return { error: whyAgain(t, error?.code ?? "generic"), values };
  if (!data) return failed(t, response.status, error, values);
  await keepStart({ browser: data.browser_token, lang, next: text(form, "next") });
  redirect(data.url);
}

/** The headers and the address of what a form is about. */
function about(form: FormData) {
  const lang = localeOfForm(form);
  const organisation = text(form, "organisation");
  return { lang, back: organisationPath(lang, organisation, "settings/sso"), organisation: { organisation_id: organisation } };
}

export async function addDomain(_: FormState, form: FormData): Promise<FormState> {
  const { lang, back, organisation } = about(form);
  const values = { domain: text(form, "domain") };
  const { refused } = await send(lang, back, (headers) => api.POST("/organisations/{organisation_id}/sso/domains", { headers, params: { path: organisation }, body: values }), values);
  return changed(refused);
}

export async function checkDomain(_: FormState, form: FormData): Promise<FormState> {
  const { lang, back, organisation } = about(form);
  const path = { ...organisation, domain_id: text(form, "domain") };
  const { refused } = await send(lang, back, (headers) => api.POST("/organisations/{organisation_id}/sso/domains/{domain_id}/check", { headers, params: { path } }));
  return changed(refused);
}

export async function deleteDomain(_: FormState, form: FormData): Promise<FormState> {
  const { lang, back, organisation } = about(form);
  const path = { ...organisation, domain_id: text(form, "domain") };
  const { refused } = await send(lang, back, (headers) => api.DELETE("/organisations/{organisation_id}/sso/domains/{domain_id}", { headers, params: { path } }));
  return changed(refused);
}

export async function saveProvider(_: FormState, form: FormData): Promise<FormState> {
  const { lang, back, organisation } = about(form);
  const role = text(form, "role");
  const new_people = role ? roleOfKey(role) : null;
  if (text(form, "kind") === "saml") {
    const values = { metadata: lines(form, "metadata"), role };
    const isText = !values.metadata || values.metadata.startsWith("<");
    const body = { kind: "saml" as const, metadata_url: isText ? null : values.metadata, metadata_text: isText ? values.metadata : null, new_people };
    const { refused } = await send(lang, back, (headers) => api.PUT("/organisations/{organisation_id}/sso/provider", { headers, params: { path: organisation }, body }), values);
    const wrong = refused?.fields?.metadata_url ?? refused?.fields?.metadata_text;
    return changed(wrong ? { ...refused, fields: { metadata: wrong } } : refused);
  }
  const values = { issuer: text(form, "issuer"), client_id: text(form, "client_id"), role };
  const body = {
    kind: "oidc" as const,
    issuer: values.issuer,
    client_id: values.client_id,
    client_secret: text(form, "client_secret") || null,
    new_people,
  };
  const { refused } = await send(lang, back, (headers) => api.PUT("/organisations/{organisation_id}/sso/provider", { headers, params: { path: organisation }, body }), values);
  return changed(refused);
}

export async function deleteProvider(_: FormState, form: FormData): Promise<FormState> {
  const { lang, back, organisation } = about(form);
  const { refused } = await send(lang, back, (headers) => api.DELETE("/organisations/{organisation_id}/sso/provider", { headers, params: { path: organisation } }));
  return changed(refused);
}

export async function requireSso(_: FormState, form: FormData): Promise<FormState> {
  const { lang, back, organisation } = about(form);
  const body = { required: text(form, "required") === "yes" };
  const { refused } = await send(lang, back, (headers) => api.PUT("/organisations/{organisation_id}/sso/required", { headers, params: { path: organisation }, body }));
  return changed(refused);
}

export type NewTokenState = FormState & { token?: string };

export async function makeScimToken(_: NewTokenState, form: FormData): Promise<NewTokenState> {
  const { lang, back, organisation } = about(form);
  const { data, refused } = await send(lang, back, (headers) => api.POST("/organisations/{organisation_id}/sso/scim-token", { headers, params: { path: organisation } }));
  if (!data) return refused ?? {};
  refresh();
  return { done: true, token: data.token };
}

export async function deleteScimToken(_: FormState, form: FormData): Promise<FormState> {
  const { lang, back, organisation } = about(form);
  const { refused } = await send(lang, back, (headers) => api.DELETE("/organisations/{organisation_id}/sso/scim-token", { headers, params: { path: organisation } }));
  return changed(refused);
}

function changed(refused?: FormState): FormState {
  if (refused) return refused;
  refresh();
  return { done: true };
}
