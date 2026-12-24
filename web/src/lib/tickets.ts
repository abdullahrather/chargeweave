import "server-only";
import { cache } from "react";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { dataOf, listMembers, organisationPath } from "./organisations";
import { authorization } from "./session";

export const TICKETS_PAGE = 50;

export async function listTickets(lang: Locale, id: string, query: { done?: boolean; mine?: boolean; station_id?: string; skip?: number }) {
  const back = organisationPath(lang, id, "tickets");
  const params = { path: { organisation_id: id }, query: { ...query, limit: TICKETS_PAGE } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/tickets", { headers: await authorization(lang, back), params }));
}

export const getTicket = cache(async (lang: Locale, id: string, ticket: string) => {
  const back = organisationPath(lang, id, `tickets/${encodeURIComponent(ticket)}`);
  const options = { headers: await authorization(lang, back), params: { path: { organisation_id: id, ticket_id: ticket } } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/tickets/{ticket_id}", options));
});

/** The members who can be given work. */
export async function listWorkers(lang: Locale, id: string) {
  const members = await listMembers(lang, id);
  return members.filter(({ permissions }) => permissions.includes("tickets.work")).map(({ user_id, name }) => ({ id: user_id, name }));
}
