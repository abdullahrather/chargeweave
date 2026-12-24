"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { api } from "./api/client";
import { failed, localeOfForm, reach, text, type FormState } from "./form-state";

export async function payAsGuest(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const t = getDictionary(lang);
  const path = { code: text(form, "code"), evse: Number(text(form, "evse")) };
  const answer = await reach(() => api.POST("/guests/points/{code}/{evse}/payments", { params: { path }, body: { language: lang } }));
  if (!answer) return { error: t.errors.generic };
  const { data, error, response } = answer;
  if (data) redirect(data.url);
  const reasons: Record<string, string> = t.guests.refusals;
  const reason = reasons[error?.code ?? ""];
  if (reason) {
    refresh();
    return { error: reason };
  }
  return failed(t, response.status, error);
}

export async function stopAsGuest(_: FormState, form: FormData): Promise<FormState> {
  const t = getDictionary(localeOfForm(form));
  const answer = await reach(() => api.POST("/guests/payments/{token}/stop", { params: { path: { token: text(form, "token") } } }));
  if (!answer) return { error: t.errors.generic };
  // 409: it stopped by itself in the meantime, which the page says.
  if (!answer.response.ok && answer.response.status !== 409) return failed(t, answer.response.status, answer.error);
  refresh();
  return { done: true };
}
