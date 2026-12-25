import "server-only";
import { cache } from "react";
import type { Locale } from "@/i18n/locales";
import { api, type Problem } from "./api/client";
import { isTooLarge } from "./files";
import { dataOf, organisationPath } from "./organisations";
import { authorization, sessionToken } from "./session";

const optionsFor = async (lang: Locale, id: string, page: string) => {
  const back = organisationPath(lang, id, page);
  return { back, headers: await authorization(lang, back), path: { organisation_id: id } };
};

/** For the tabs of every page, so nobody should come back to the assistant because of it. */
export const getAssistant = cache(async (lang: Locale, id: string) => {
  const { back, headers, path } = await optionsFor(lang, id, "");
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/assistant", { headers, params: { path } }));
});

/** Whether questions can be asked: the server has a model, and the organisation wants it. */
export async function canAsk(lang: Locale, id: string): Promise<boolean> {
  const { set_up, on } = await getAssistant(lang, id);
  return set_up && on;
}

export async function listConversations(lang: Locale, id: string) {
  const { back, headers, path } = await optionsFor(lang, id, "assistant");
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/conversations", { headers, params: { path } }));
}

export const getConversation = cache(async (lang: Locale, id: string, conversation: string) => {
  const { back, headers, path } = await optionsFor(lang, id, `assistant/${encodeURIComponent(conversation)}`);
  const params = { path: { ...path, conversation_id: conversation } };
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/conversations/{conversation_id}", { headers, params }));
});

/** What was found out about an alarm or a ticket, newest first. */
export async function listInvestigations(lang: Locale, id: string, about: { alarm_id: string } | { ticket_id: string }) {
  const { back, headers, path } = await optionsFor(lang, id, "alarm_id" in about ? `alarms/${about.alarm_id}` : `tickets/${about.ticket_id}`);
  return dataOf(lang, back, await api.GET("/organisations/{organisation_id}/investigations", { headers, params: { path, query: about } }));
}

/** Passes a question on, and the answer back as it comes. The browser can't ask the API itself: it doesn't know the session. */
export async function ask(what: "questions" | "investigations", organisation: string, request: Request): Promise<Response> {
  const token = await sessionToken();
  if (!token) return new Response(null, { status: 401 });
  if (isTooLarge(request, 100_000)) return new Response(null, { status: 413 });
  const body = await request.json().catch(() => null);
  const { response, error } = await api.POST(`/organisations/{organisation_id}/${what}`, {
    headers: { Authorization: `Bearer ${token}` },
    params: { path: { organisation_id: organisation } },
    // The API checks it.
    body,
    parseAs: "stream",
    signal: request.signal,
  });
  if (!response.ok) return Response.json({ code: (error as Problem | undefined)?.code }, { status: response.status });
  return new Response(response.body, {
    headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-store", "X-Accel-Buffering": "no" },
  });
}
