"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { api } from "./api/client";
import { failed, lines, localeOfForm, reach, text, type FormState } from "./form-state";

export async function payAsGuest(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const t = getDictionary(lang);
  const path = { code: text(form, "code"), evse: Number(text(form, "evse")) };
  const values = { bill_to: lines(form, "bill_to") };
  const answer = await reach(() => api.POST("/guests/points/{code}/{evse}/payments", { params: { path }, body: { language: lang, bill_to: values.bill_to || null, app: false } }));
  if (!answer) return { error: t.errors.generic, values };
  const { data, error, response } = answer;
  if (data) redirect(data.url);
  const reasons: Record<string, string> = t.guests.refusals;
  const reason = reasons[error?.code ?? ""];
  if (reason) {
    refresh();
    return { error: reason, values };
  }
  return failed(t, response.status, error, values);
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

export async function emailInvoices(_: FormState, form: FormData): Promise<FormState> {
  const t = getDictionary(localeOfForm(form));
  const values = { email: text(form, "email") };
  const answer = await reach(() => api.POST("/guests/payments/{token}/invoices/email", { params: { path: { token: text(form, "token") } }, body: values }));
  if (!answer) return { error: t.errors.generic, values };
  if (!answer.response.ok) return failed(t, answer.response.status, answer.error, values);
  return { done: true, values };
}
