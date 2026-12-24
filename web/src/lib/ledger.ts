import "server-only";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { dataOf, organisationPath } from "./organisations";
import { authorization, sessionToken } from "./session";

export const LEDGER_PAGE = 50;

export async function listRevenue(lang: Locale, id: string, year: number) {
  const back = organisationPath(lang, id, "revenue");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id }, query: { year } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/revenue", options));
}

export async function listBalances(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "revenue");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/ledger/balances", options));
}

export async function listLedger(lang: Locale, id: string, query: { month?: string; q?: string; before?: string }) {
  const back = organisationPath(lang, id, "revenue/ledger");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id }, query: { ...query, limit: LEDGER_PAGE } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/ledger", options));
}

export async function listPayments(lang: Locale, id: string, query: { before?: string; session_id?: string }) {
  const back = organisationPath(lang, id, "revenue/payments");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id }, query: { ...query, limit: LEDGER_PAGE } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/payments", options));
}

/** A month as a file. */
export async function exportLedger(organisation: string, month: string): Promise<Response> {
  const token = await sessionToken();
  if (!token) return new Response(null, { status: 401 });
  const { response } = await api.GET("/organisations/{organisation_id}/ledger/export", {
    headers: { Authorization: `Bearer ${token}` },
    params: { path: { organisation_id: organisation }, query: { month } },
    parseAs: "stream",
  });
  if (!response.ok) return new Response(null, { status: response.status });
  return new Response(response.body, {
    headers: {
      "Content-Type": "text/csv; charset=utf-8",
      "Content-Disposition": `attachment; filename="ledger-${month}.csv"`,
      "Cache-Control": "no-store",
    },
  });
}
