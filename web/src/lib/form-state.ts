import type { Dictionary } from "@/i18n/dictionaries";
import { defaultLocale, hasLocale, locales, type Locale } from "@/i18n/locales";
import type { Problem } from "./api/client";

/** What a form shows after it was sent. Passwords are never sent back. */
export type FormState = {
  done?: boolean;
  error?: string;
  fields?: Record<string, string>;
  values?: Record<string, string>;
  /** Sign-in was refused because the email address isn't confirmed yet. */
  unverified?: boolean;
};

export function text(form: FormData, name: string): string {
  const value = form.get(name);
  return typeof value === "string" ? value : "";
}

/** Text of several lines. Browsers send them with a carriage return. */
export function lines(form: FormData, name: string): string {
  return text(form, name).replaceAll("\r\n", "\n").trim();
}

/** A whole number, null for an empty field, or undefined for anything else. */
export function readLimit(value: string): number | null | undefined {
  const digits = value.trim();
  if (!digits) return null;
  return /^\d{1,6}$/.test(digits) ? Number(digits) : undefined;
}

export function localeOfForm(form: FormData): Locale {
  const lang = text(form, "lang");
  return hasLocale(lang) ? lang : defaultLocale;
}

/** Runs a call to the API; null when the API can't be reached. */
export async function reach<T>(call: () => Promise<T>): Promise<T | null> {
  try {
    return await call();
  } catch (error) {
    console.error("The API can't be reached", error);
    return null;
  }
}

/** The form state for an answer that isn't a success, in the visitor's language. */
export function failed(t: Dictionary, status: number, problem?: Problem, values?: Record<string, string>): FormState {
  if (status === 429) return { error: t.errors.rateLimited, values };
  if (status === 422 && problem?.fields) {
    const fields = Object.entries(problem.fields).map(([field, reason]) => [field, t.reasons[reason]]);
    return { fields: Object.fromEntries(fields), values };
  }
  return { error: t.errors.generic, values };
}

const base = "http://website.invalid";

/** A page on this website to go to after signing in; null for any other address. */
export function safeNext(next: string): string | null {
  if (!next.startsWith("/")) return null;
  let url: URL;
  try {
    url = new URL(next, base);
  } catch {
    return null;
  }
  if (url.origin !== base) return null;
  if (!locales.some((locale) => url.pathname.startsWith(`/${locale}/`))) return null;
  return url.pathname + url.search;
}
