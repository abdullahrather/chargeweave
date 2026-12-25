import "server-only";
import { notFound } from "next/navigation";
import { cache } from "react";
import type { Locale } from "@/i18n/locales";
import { api, type Delivery, type Permission, type Problem } from "./api/client";
import { passOn } from "./files";
import { authorization, sessionToken, signInFirst } from "./session";
import { signInWithSsoFirst } from "./sso";

// What the pages of an organisation read. Each call happens once per request, however many parts of
// the page ask.

export function organisationPath(lang: Locale, id: string, page = ""): string {
  return `/${lang}/organisations/${encodeURIComponent(id)}${page && `/${page}`}`;
}

/**
 * The data of an answer. Whatever the person may not see is "not found": 403 for pages only owners
 * have, 404 for other organisations, and 422 for an address that isn't an ID.
 */
export function dataOf<T>(lang: Locale, back: string, answer: { data?: T; error?: unknown; response: Response }): T {
  const { status } = answer.response;
  if (status === 401) signInFirst(lang, back);
  if ((answer.error as Problem | undefined)?.code === "sso_required") signInWithSsoFirst(lang, back);
  if (status === 403 || status === 404 || status === 422) notFound();
  if (answer.data === undefined) throw new Error(`The API answered ${status}`);
  return answer.data;
}

export const listOrganisations = cache(async (lang: Locale) => {
  const back = `/${lang}/organisations`;
  return dataOf(lang, back, await api.GET("/organisations", { headers: await authorization(lang, back) }));
});

export const getOrganisation = cache(async (lang: Locale, id: string) => {
  const back = organisationPath(lang, id);
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}", options));
});

export async function exportOrganisation(id: string): Promise<Response> {
  const token = await sessionToken();
  if (!token) return new Response(null, { status: 401 });
  const { response } = await api.GET("/organisations/{organisation_id}/export", {
    headers: { Authorization: `Bearer ${token}` },
    params: { path: { organisation_id: id } },
    parseAs: "stream",
  });
  return passOn(response);
}

export const listPasskeys = cache(async (lang: Locale, back: string) => dataOf(lang, back, await api.GET("/me/passkeys", { headers: await authorization(lang, back) })));

/** What the signed-in person may do: `(await permissionsOf(lang, id))("prices.manage")`. */
export async function permissionsOf(lang: Locale, id: string): Promise<(permission: Permission) => boolean> {
  const { permissions } = await getOrganisation(lang, id);
  return (permission) => permissions.includes(permission);
}

export async function may(lang: Locale, id: string, permission: Permission): Promise<boolean> {
  return (await permissionsOf(lang, id))(permission);
}

export const listRoles = cache(async (lang: Locale, id: string) => {
  const back = organisationPath(lang, id, "members/roles");
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/roles", { headers: await authorization(lang, back), params: { path: { organisation_id: id } } }));
});

export async function listApiKeys(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "settings/api-keys");
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/api-keys", { headers: await authorization(lang, back), params: { path: { organisation_id: id } } }));
}

export async function getSso(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "settings/sso");
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/sso", { headers: await authorization(lang, back), params: { path: { organisation_id: id } } }));
}

export async function listWebhooks(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "settings/webhooks");
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/webhooks", { headers: await authorization(lang, back), params: { path: { organisation_id: id } } }));
}

export const DELIVERY_PAGE = 50;

export async function listDeliveries(lang: Locale, id: string, webhook: string, state?: Delivery["state"], before?: string) {
  const back = organisationPath(lang, id, `settings/webhooks/${webhook}`);
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id, webhook_id: webhook }, query: { state, before } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/webhooks/{webhook_id}/deliveries", options));
}

export const listMembers = cache(async (lang: Locale, id: string) => {
  const back = organisationPath(lang, id, "members");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/members", options));
});

export const listInvitations = cache(async (lang: Locale, id: string) => {
  const back = organisationPath(lang, id, "members");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/invitations", options));
});

export const HISTORY_PAGE = 50;

export const listHistory = cache(async (lang: Locale, id: string, before?: string) => {
  const back = organisationPath(lang, id, "history");
  const options = {
    headers: await authorization(lang, back),
    params: { path: { organisation_id: id }, query: { before, limit: HISTORY_PAGE } },
  };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/audit-log", options));
});
