import "server-only";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import type { Dictionary } from "@/i18n/dictionaries";
import { defaultLocale, hasLocale, type Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { reach, safeNext } from "./form-state";
import { keepSession } from "./session";

/** Shows that whoever comes back from the provider is who went there, and says where they wanted to go. */
const COOKIE = "chargeweave_sso";
const MINUTES = 10;

type Kept = { browser: string; lang: Locale; next: string };

export async function keepStart(kept: Kept): Promise<void> {
  (await cookies()).set(COOKIE, JSON.stringify(kept), {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    // Coming back from the provider is a link from another website, which this lets through.
    sameSite: "lax",
    path: "/sso",
    maxAge: MINUTES * 60,
  });
}

export async function readStart(): Promise<Kept | null> {
  try {
    const { browser, lang, next } = JSON.parse((await cookies()).get(COOKIE)?.value ?? "") as Record<string, unknown>;
    if (typeof browser !== "string" || typeof next !== "string") return null;
    return { browser, next, lang: typeof lang === "string" && hasLocale(lang) ? lang : defaultLocale };
  } catch {
    return null;
  }
}

/** The page for signing in with the organisation's accounts. */
export function ssoPath(lang: Locale, query: { next?: string; reason?: string }): string {
  const given = Object.entries(query).filter(([, value]) => value);
  return `/${lang}/sign-in/sso${given.length > 0 ? `?${new URLSearchParams(given)}` : ""}`;
}

/** For an organisation that lets its members in only that way. */
export function signInWithSsoFirst(lang: Locale, next: string): never {
  redirect(ssoPath(lang, { next, reason: "sso_required" }));
}

/** Signs in with what the provider sent the browser back with. Gives the page that comes next. */
export async function finishSignIn(query: URLSearchParams): Promise<string> {
  // Began in the technician app, which has what this browser hasn't.
  if (query.get("state")?.endsWith(".app")) return `/sign-in/app?${query}`;
  const start = await readStart();
  const lang = start?.lang ?? defaultLocale;
  const again = (reason: string) => ssoPath(lang, { next: start?.next, reason });
  (await cookies()).delete({ name: COOKIE, path: "/sso" });
  const [state, code] = [query.get("state"), query.get("code")];
  // Such as because the person changed their mind, or may not use this program.
  const error = query.get("error");
  if (error) return again(error.startsWith("sso_") ? error : "refused");
  if (!start || !state || !code) return again("sso_failed");
  const result = await reach(() => api.POST("/auth/sso/finish", { body: { state, code, browser_token: start.browser, device_name: "Web" } }));
  if (!result?.data) return again(result?.error?.code ?? "generic");
  await keepSession(result.data);
  return safeNext(start.next) ?? `/${lang}/organisations`;
}

/**
 * Takes what a SAML provider had the browser send. It comes from the provider's website, so the
 * browser keeps back the cookie that keepStart made. Gives the way on, where it has it again.
 */
export async function takeSamlAnswer(form: FormData | null): Promise<string> {
  const [saml_response, state] = [form?.get("SAMLResponse"), form?.get("RelayState")];
  if (typeof saml_response !== "string" || typeof state !== "string") return "/sso/callback?error=sso_failed";
  const result = await reach(() => api.POST("/auth/sso/saml", { body: { saml_response, relay_state: state } }));
  const code = result?.error?.code;
  const found: Record<string, string> = result?.data ?? { error: code?.startsWith("sso_") ? code : "sso_failed" };
  return `/sso/callback?${new URLSearchParams({ state, ...found })}`;
}

/** Why somebody is here again, in their language. The code comes from the address, so it may be anything. */
export function whyAgain(t: Dictionary, reason: string): string | undefined {
  if (!reason || reason === "sso_required") return undefined;
  const reasons: Record<string, string> = t.sso.reasons;
  return Object.hasOwn(reasons, reason) ? reasons[reason] : t.errors.generic;
}
