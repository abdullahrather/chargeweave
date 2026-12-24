"use server";

import { refresh } from "next/cache";
import { api } from "./api/client";
import { localeOfForm, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

export async function deletePhoto(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, ticket, photo] = ["organisation", "ticket", "photo"].map((field) => text(form, field));
  const { refused } = await send(lang, organisationPath(lang, organisation, `tickets/${encodeURIComponent(ticket)}`), (headers) =>
    api.DELETE("/organisations/{organisation_id}/tickets/{ticket_id}/photos/{photo_id}", {
      headers,
      params: { path: { organisation_id: organisation, ticket_id: ticket, photo_id: photo } },
    }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}
