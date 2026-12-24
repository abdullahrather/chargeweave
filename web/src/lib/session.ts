import "server-only";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";
import type { Locale } from "@/i18n/locales";
import { api, type Me } from "./api/client";

/** The cookie holding the API's session token. Only the website's server reads it. */
export const SESSION_COOKIE = "chargeweave_session";

export async function sessionToken(): Promise<string | undefined> {
  return (await cookies()).get(SESSION_COOKIE)?.value;
}

export async function keepSession({ token, expires_at }: { token: string; expires_at: string }): Promise<void> {
  (await cookies()).set(SESSION_COOKIE, token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    expires: new Date(expires_at),
  });
}

/** Sends the visitor to sign in, and back to the page afterwards. */
export function signInFirst(lang: Locale, back: string): never {
  redirect(`/${lang}/sign-in?next=${encodeURIComponent(back)}`);
}

/** The header that says who is asking; visitors who aren't signed in do that first. */
export async function authorization(lang: Locale, back: string) {
  const token = await sessionToken();
  if (!token) signInFirst(lang, back);
  return { Authorization: `Bearer ${token}` };
}

/** The signed-in person, or null. */
export const currentUser = cache(async (): Promise<Me | null> => {
  const token = await sessionToken();
  if (!token) return null;
  const { data, response } = await api.GET("/me", { headers: { Authorization: `Bearer ${token}` } });
  if (response.status === 401) return null;
  if (!data) throw new Error(`GET /me answered ${response.status}`);
  return data;
});
