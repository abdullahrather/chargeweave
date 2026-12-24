import "server-only";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { passOn } from "./files";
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

export async function reconcile(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "revenue/payments");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/payments/reconciliation", options));
}

export async function listStatements(lang: Locale, id: string, query: { before?: string }) {
  const back = organisationPath(lang, id, "revenue/statements");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id }, query: { ...query, limit: LEDGER_PAGE } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/statements", options));
}

export async function getAgreement(lang: Locale, id: string, site: string) {
  const back = organisationPath(lang, id, `sites/${site}`);
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id, site_id: site } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/sites/{site_id}/agreement", options));
}

export async function getInvoiceDetails(lang: Locale, id: string) {
  const back = organisationPath(lang, id, "settings");
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/invoice-details", options));
}

/** A month as a file. */
export async function exportLedger(organisation: string, month: string, lines: "bookings" | "accounts"): Promise<Response> {
  const token = await sessionToken();
  if (!token) return new Response(null, { status: 401 });
  const { response } = await api.GET("/organisations/{organisation_id}/ledger/export", {
    headers: { Authorization: `Bearer ${token}` },
    params: { path: { organisation_id: organisation }, query: { month, lines } },
    parseAs: "stream",
  });
  return passOn(response);
}

export async function getInvoice(organisation: string, invoice: string): Promise<Response> {
  const token = await sessionToken();
  if (!token) return new Response(null, { status: 401 });
  const { response } = await api.GET("/organisations/{organisation_id}/invoices/{invoice_id}", {
    headers: { Authorization: `Bearer ${token}` },
    params: { path: { organisation_id: organisation, invoice_id: invoice } },
    parseAs: "stream",
  });
  return passOn(response);
}

export async function getStatement(lang: Locale, organisation: string, statement: string): Promise<Response> {
  const token = await sessionToken();
  if (!token) return new Response(null, { status: 401 });
  const { response } = await api.GET("/organisations/{organisation_id}/statements/{statement_id}", {
    headers: { Authorization: `Bearer ${token}` },
    params: { path: { organisation_id: organisation, statement_id: statement }, query: { language: lang } },
    parseAs: "stream",
  });
  return passOn(response);
}
