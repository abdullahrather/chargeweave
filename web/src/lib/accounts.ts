"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { api } from "./api/client";
import { failed, localeOfForm, reach, safeNext, text, type FormState } from "./form-state";
import { SESSION_COOKIE, sessionToken } from "./session";

export async function signUp(_: FormState, form: FormData): Promise<FormState> {
  const locale = localeOfForm(form);
  const t = getDictionary(locale);
  const values = { name: text(form, "name"), email: text(form, "email") };
  const result = await reach(() =>
    api.POST("/auth/sign-up", { body: { ...values, password: text(form, "password"), locale } }),
  );
  if (!result) return { error: t.errors.generic, values };
  if (result.response.status === 202) return { done: true, values };
  return failed(t, result.response.status, result.error, values);
}

export async function resendVerification(_: FormState, form: FormData): Promise<FormState> {
  const t = getDictionary(localeOfForm(form));
  const values = { email: text(form, "email") };
  const result = await reach(() => api.POST("/auth/resend-verification", { body: values }));
  if (!result) return { error: t.errors.generic, values };
  if (result.response.status === 202) return { done: true, values };
  return failed(t, result.response.status, result.error, values);
}

export async function signIn(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const t = getDictionary(lang);
  const values = { email: text(form, "email") };
  const result = await reach(() =>
    api.POST("/auth/sign-in", { body: { ...values, password: text(form, "password"), device_name: "Web" } }),
  );
  if (!result) return { error: t.errors.generic, values };
  const { data, response } = result;
  if (response.status === 401) return { error: t.signIn.wrong, values };
  if (response.status === 403) return { error: t.signIn.notVerified, unverified: true, values };
  if (!data) return failed(t, response.status, result.error, values);

  (await cookies()).set(SESSION_COOKIE, data.token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    expires: new Date(data.expires_at),
  });
  redirect(safeNext(text(form, "next")) ?? `/${lang}/organisations`);
}

export async function verifyEmail(_: FormState, form: FormData): Promise<FormState> {
  const t = getDictionary(localeOfForm(form));
  const result = await reach(() => api.POST("/auth/verify-email", { body: { token: text(form, "token") } }));
  if (!result) return { error: t.errors.generic };
  const { response, error } = result;
  if (response.status === 204) return { done: true };
  if (response.status === 400 || response.status === 422) return { error: t.verify.failed };
  return failed(t, response.status, error);
}

export async function forgotPassword(_: FormState, form: FormData): Promise<FormState> {
  const t = getDictionary(localeOfForm(form));
  const values = { email: text(form, "email") };
  const result = await reach(() => api.POST("/auth/forgot-password", { body: values }));
  if (!result) return { error: t.errors.generic, values };
  if (result.response.status === 202) return { done: true, values };
  return failed(t, result.response.status, result.error, values);
}

export async function resetPassword(_: FormState, form: FormData): Promise<FormState> {
  const t = getDictionary(localeOfForm(form));
  const body = { token: text(form, "token"), password: text(form, "password") };
  const result = await reach(() => api.POST("/auth/reset-password", { body }));
  if (!result) return { error: t.errors.generic };
  const { response, error } = result;
  if (response.status === 204) return { done: true };
  if (response.status === 400 || error?.fields?.token) return { error: t.reset.failed };
  return failed(t, response.status, error);
}

export async function signOut(form: FormData): Promise<void> {
  const token = await sessionToken();
  if (token) {
    // The cookie goes either way; without an answer the session ends when it expires.
    await reach(() => api.POST("/auth/sign-out", { headers: { Authorization: `Bearer ${token}` } }));
    (await cookies()).delete(SESSION_COOKIE);
  }
  redirect(`/${localeOfForm(form)}`);
}
