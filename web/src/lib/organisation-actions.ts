"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { api, type Problem, type Role } from "./api/client";
import { failed, localeOfForm, reach, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { authorization, signInFirst } from "./session";

type Answer<T> = { data?: T; error?: Problem; response: Response };

/** Sends a change to the API as the signed-in person. Gives the data, or what the form shows. */
async function send<T>(
  lang: Locale,
  back: string,
  call: (headers: { Authorization: string }) => Promise<Answer<T>>,
  values?: Record<string, string>,
): Promise<{ data?: T; refused?: FormState }> {
  const t = getDictionary(lang);
  const headers = await authorization(lang, back);
  const answer = await reach(() => call(headers));
  if (!answer) return { refused: { error: t.errors.generic, values } };
  const { data, error, response } = answer;
  if (response.ok) return { data };
  if (response.status === 401) signInFirst(lang, back);
  if (response.status === 409) {
    const text = error?.code === "last_owner" ? t.members.lastOwner : t.members.alreadyMember;
    return { refused: { error: text, values } };
  }
  // Someone else removed it, or changed what this person may do.
  if (response.status === 403 || response.status === 404) return { refused: { error: t.errors.gone, values } };
  return { refused: failed(t, response.status, error, values) };
}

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
  redirect(organisationPath(lang, data.id, "members"));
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
        body: { email: values.email, role: values.role as Role },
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
      body: { role: text(form, "role") as Role },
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
  if (data) redirect(organisationPath(lang, data.id, "members"));
  if (response.status === 401) signInFirst(lang, back);
  if (response.status === 403) return { error: t.invitation.wrongAccount };
  if (response.status === 400 || response.status === 422) return { error: t.invitation.failed };
  return { error: t.errors.generic };
}
