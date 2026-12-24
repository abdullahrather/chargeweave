"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { api, type ChecklistStep, type TicketStep } from "./api/client";
import { lines, localeOfForm, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";
import { readAnswer } from "./step-answers";

/** Adds a checklist, or changes the one there is. */
export async function saveChecklist(
  _: FormState,
  { lang, organisation, checklist, name, steps }: { lang: Locale; organisation: string; checklist?: string; name: string; steps: ChecklistStep[] },
): Promise<FormState> {
  const page = organisationPath(lang, organisation, "tickets/checklists");
  const body = { name, steps };
  const { refused } = await send(lang, page, (headers) =>
    checklist
      ? api.PUT("/organisations/{organisation_id}/checklists/{checklist_id}", { headers, params: { path: { organisation_id: organisation, checklist_id: checklist } }, body })
      : api.POST("/organisations/{organisation_id}/checklists", { headers, params: { path: { organisation_id: organisation } }, body }),
  );
  if (refused) return refused;
  redirect(page);
}

export async function deleteChecklist(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, checklist] = ["organisation", "checklist"].map((field) => text(form, field));
  const page = organisationPath(lang, organisation, "tickets/checklists");
  const { refused } = await send(lang, page, (headers) =>
    api.DELETE("/organisations/{organisation_id}/checklists/{checklist_id}", { headers, params: { path: { organisation_id: organisation, checklist_id: checklist } } }),
  );
  if (refused) return refused;
  redirect(page);
}

const ticketPage = (lang: Locale, organisation: string, ticket: string) => organisationPath(lang, organisation, `tickets/${encodeURIComponent(ticket)}`);

export async function giveChecklist(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, ticket, checklist] = ["organisation", "ticket", "checklist"].map((field) => text(form, field));
  const { refused } = await send(lang, ticketPage(lang, organisation, ticket), (headers) =>
    api.POST("/organisations/{organisation_id}/tickets/{ticket_id}/checklists", {
      headers,
      params: { path: { organisation_id: organisation, ticket_id: ticket } },
      body: { checklist_id: checklist },
    }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function dropChecklist(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, ticket, copy] = ["organisation", "ticket", "copy"].map((field) => text(form, field));
  const { refused } = await send(lang, ticketPage(lang, organisation, ticket), (headers) =>
    api.DELETE("/organisations/{organisation_id}/tickets/{ticket_id}/checklists/{copy_id}", {
      headers,
      params: { path: { organisation_id: organisation, ticket_id: ticket, copy_id: copy } },
    }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function answerStep(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, ticket, step, kind] = ["organisation", "ticket", "step", "kind"].map((field) => text(form, field));
  const values = { value: lines(form, "value") };
  const value = readAnswer(kind as TicketStep["answer"], values.value);
  if (value === undefined) return { fields: { value: getDictionary(lang).reasons.invalid }, values };
  const { refused } = await send(
    lang,
    ticketPage(lang, organisation, ticket),
    (headers) =>
      api.PUT("/organisations/{organisation_id}/tickets/{ticket_id}/steps/{step_id}", {
        headers,
        params: { path: { organisation_id: organisation, ticket_id: ticket, step_id: step } },
        body: { value },
      }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}
