"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import type { Ticket } from "./api/client";
import { api } from "./api/client";
import { lines, localeOfForm, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

export async function addTicket(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const values = valuesOf(form);
  // Where it is: "station:…", "site:…" or "alarm:…".
  const [kind, place] = values.place.split(":");
  const { data, refused } = await send(
    lang,
    organisationPath(lang, id, "tickets/new"),
    (headers) =>
      api.POST("/organisations/{organisation_id}/tickets", {
        headers,
        params: { path: { organisation_id: id } },
        body: {
          title: values.title,
          description: values.description || null,
          kind: values.kind as Ticket["kind"],
          priority: values.priority as Ticket["priority"],
          due_on: values.due_on || null,
          assigned_to: values.assigned_to || null,
          checklist_id: values.checklist_id || null,
          [`${kind}_id`]: place,
        },
      }),
    values,
  );
  if (refused) return refused;
  redirect(organisationPath(lang, id, `tickets/${data!.id}`));
}

/** Changes only what the visitor has changed, so that it doesn't undo what others did meanwhile. */
export async function changeTicket(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const ticket = text(form, "ticket");
  const values = valuesOf(form);
  const changed = Object.entries(values).filter(([name, value]) => form.has(name) && value !== text(form, `was_${name}`).replaceAll("\r\n", "\n"));
  // An empty title is wrong, and an empty anything else means none.
  const body = Object.fromEntries(changed.map(([name, value]) => [name, name === "title" ? value : value || null]));
  const { refused } = await send(
    lang,
    organisationPath(lang, id, `tickets/${encodeURIComponent(ticket)}`),
    (headers) =>
      api.PATCH("/organisations/{organisation_id}/tickets/{ticket_id}", {
        headers,
        params: { path: { organisation_id: id, ticket_id: ticket } },
        body,
      }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

const NAMES = ["title", "kind", "priority", "state", "due_on", "assigned_to", "checklist_id", "place"] as const;

function valuesOf(form: FormData) {
  const values = Object.fromEntries(NAMES.map((name) => [name, text(form, name)])) as Record<(typeof NAMES)[number], string>;
  return { ...values, description: lines(form, "description"), note: lines(form, "note") };
}
