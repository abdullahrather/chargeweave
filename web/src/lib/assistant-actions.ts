"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { api } from "./api/client";
import { localeOfForm, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

export async function setAssistant(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const body = { on: text(form, "on") === "yes" };
  const { refused } = await send(lang, organisationPath(lang, id, "settings"), (headers) =>
    api.PUT("/organisations/{organisation_id}/assistant", { headers, params: { path: { organisation_id: id } }, body }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function deleteConversation(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const conversation = text(form, "conversation");
  const { refused } = await send(lang, organisationPath(lang, id, `assistant/${encodeURIComponent(conversation)}`), (headers) =>
    api.DELETE("/organisations/{organisation_id}/conversations/{conversation_id}", {
      headers,
      params: { path: { organisation_id: id, conversation_id: conversation } },
    }),
  );
  if (refused) return refused;
  redirect(organisationPath(lang, id, "assistant"));
}
