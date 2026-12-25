import "server-only";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { dataOf, organisationPath } from "./organisations";
import { authorization } from "./session";

export async function getBranding(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "settings/branding");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/branding", options));
}

/** Everyone may see it, and a new one has another address. */
export async function getLogo(logo: string): Promise<Response> {
  const { response } = await api.GET("/guests/logos/{logo_id}", { params: { path: { logo_id: logo } }, parseAs: "stream" });
  if (!response.ok) return new Response(null, { status: 404 });
  return new Response(response.body, { headers: { "Content-Type": "image/png", "Cache-Control": "public, max-age=31536000, immutable" } });
}
