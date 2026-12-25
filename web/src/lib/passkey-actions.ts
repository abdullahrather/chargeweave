"use server";

import { refresh } from "next/cache";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { api, type Problem } from "./api/client";
import { failed, localeOfForm, reach, safeNext, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { authorization, keepSession, SESSION_COOKIE, signInFirst } from "./session";

/** What the browser is to do with a passkey, or why not. */
export type Asked = { options?: Record<string, unknown>; error?: string; confirmFirst?: boolean };
export type PasskeyState = FormState & { confirmFirst?: boolean };
type Credential = Record<string, unknown>;

export async function askForPasskey(lang: Locale): Promise<Asked> {
  const t = getDictionary(lang);
  const result = await reach(() => api.POST("/auth/passkey-options"));
  if (!result) return { error: t.errors.generic };
  return result.data ?? { error: failed(t, result.response.status).error };
}

export async function signInWithPasskey(lang: Locale, next: string, credential: Credential): Promise<{ error?: string }> {
  const t = getDictionary(lang);
  const result = await reach(() => api.POST("/auth/passkey", { body: { credential, device_name: "Web" } }));
  if (!result) return { error: t.errors.generic };
  if (result.response.status === 401) return { error: t.passkeys.unknown };
  if (!result.data) return { error: failed(t, result.response.status, result.error).error ?? t.errors.generic };
  await keepSession(result.data);
  redirect(safeNext(next) ?? `/${lang}/organisations`);
}

/** Why something was refused that needs to know for sure who is there. */
function refused(lang: Locale, response: Response, problem?: Problem, values?: Record<string, string>, back = `/${lang}/account`): PasskeyState {
  const t = getDictionary(lang);
  if (response.status === 401) signInFirst(lang, back);
  if (problem?.code === "confirm_first") return { confirmFirst: true, values };
  if (problem?.code === "invalid_credentials") return { error: t.passkeys.wrongPassword, values };
  if (problem?.code === "unknown_passkey" || problem?.code === "invalid_passkey") return { error: t.passkeys.unusable, values };
  if (problem?.code === "last_owner") return { error: t.yourData.lastOwner, values };
  if (problem?.code === "payments_open") return { error: t.organisationData.paymentsOpen, values };
  if (problem?.code === "partners_connected") return { error: t.organisationData.partnersConnected, values };
  if (problem?.code === "too_many_passkeys") return { error: t.passkeys.tooMany, values };
  if (response.status === 404) return { error: t.errors.gone, values };
  return failed(t, response.status, problem, values);
}

export async function askForNewPasskey(lang: Locale): Promise<Asked> {
  return ask(lang, "/me/passkey-options");
}

export async function askToConfirm(lang: Locale): Promise<Asked> {
  return ask(lang, "/me/confirm-options");
}

async function ask(lang: Locale, path: "/me/passkey-options" | "/me/confirm-options"): Promise<Asked> {
  const headers = await authorization(lang, `/${lang}/account`);
  const result = await reach(() => api.POST(path, { headers }));
  if (!result) return { error: getDictionary(lang).errors.generic };
  return result.data ?? refused(lang, result.response, result.error);
}

export async function addPasskey(lang: Locale, name: string, credential: Credential): Promise<PasskeyState> {
  const headers = await authorization(lang, `/${lang}/account`);
  const values = { name };
  const result = await reach(() => api.POST("/me/passkeys", { headers, body: { name, credential } }));
  if (!result) return { error: getDictionary(lang).errors.generic, values };
  if (!result.data) return refused(lang, result.response, result.error, values);
  refresh();
  return { done: true };
}

export async function deletePasskey(_: PasskeyState, form: FormData): Promise<PasskeyState> {
  const lang = localeOfForm(form);
  const headers = await authorization(lang, `/${lang}/account`);
  const result = await reach(() => api.DELETE("/me/passkeys/{passkey_id}", { headers, params: { path: { passkey_id: text(form, "passkey") } } }));
  if (!result) return { error: getDictionary(lang).errors.generic };
  if (!result.response.ok) return refused(lang, result.response, result.error);
  refresh();
  return { done: true };
}

export async function deleteAccount(_: PasskeyState, form: FormData): Promise<PasskeyState> {
  const lang = localeOfForm(form);
  const headers = await authorization(lang, `/${lang}/account`);
  const result = await reach(() => api.DELETE("/me", { headers }));
  if (!result) return { error: getDictionary(lang).errors.generic };
  if (!result.response.ok) return refused(lang, result.response, result.error);
  (await cookies()).delete(SESSION_COOKIE);
  redirect(`/${lang}`);
}

export async function deleteOrganisation(_: PasskeyState, form: FormData): Promise<PasskeyState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const values = { name: text(form, "name") };
  const back = organisationPath(lang, id, "settings");
  const headers = await authorization(lang, back);
  const result = await reach(() => api.DELETE("/organisations/{organisation_id}", { headers, params: { path: { organisation_id: id } } }));
  if (!result) return { error: getDictionary(lang).errors.generic, values };
  if (!result.response.ok) return refused(lang, result.response, result.error, values, back);
  redirect(`/${lang}/organisations`);
}

export async function confirmWithPassword(_: PasskeyState, form: FormData): Promise<PasskeyState> {
  return confirm(localeOfForm(form), { password: text(form, "password") });
}

export async function confirmWithPasskey(lang: Locale, credential: Credential): Promise<PasskeyState> {
  return confirm(lang, { credential });
}

async function confirm(lang: Locale, body: { password: string } | { credential: Credential }): Promise<PasskeyState> {
  const headers = await authorization(lang, `/${lang}/account`);
  const result = await reach(() => api.POST("/me/confirm", { headers, body }));
  if (!result) return { error: getDictionary(lang).errors.generic };
  return result.response.ok ? { done: true } : refused(lang, result.response, result.error);
}
