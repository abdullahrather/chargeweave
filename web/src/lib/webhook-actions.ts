"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { api, type EventType } from "./api/client";
import { localeOfForm, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

export type NewWebhookState = FormState & { made?: { url: string; secret: string } };

const ids = (form: FormData) => [text(form, "organisation"), text(form, "webhook")];

function chosen(form: FormData) {
  const url = text(form, "url");
  const events = form.getAll("events") as EventType[];
  return { body: { url, events }, values: { url, events: events.join(" ") } };
}

export async function addWebhook(_: NewWebhookState, form: FormData): Promise<NewWebhookState> {
  const lang = localeOfForm(form);
  const [organisation] = ids(form);
  const { body, values } = chosen(form);
  const { data, refused } = await send(
    lang,
    organisationPath(lang, organisation, "settings/webhooks"),
    (headers) => api.POST("/organisations/{organisation_id}/webhooks", { headers, params: { path: { organisation_id: organisation } }, body }),
    values,
  );
  if (!data) return refused ?? {};
  refresh();
  return { done: true, made: { url: data.url, secret: data.secret } };
}

/** Its address and what it is told. */
export async function changeWebhook(_: FormState, form: FormData): Promise<FormState> {
  const { body, values } = chosen(form);
  return change(form, body, values);
}

export async function pauseWebhook(_: FormState, form: FormData): Promise<FormState> {
  return change(form, { paused: text(form, "paused") === "yes" });
}

async function change(form: FormData, body: { url?: string; events?: EventType[]; paused?: boolean }, values?: Record<string, string>): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, webhook] = ids(form);
  const { refused } = await send(
    lang,
    organisationPath(lang, organisation, `settings/webhooks/${webhook}`),
    (headers) =>
      api.PATCH("/organisations/{organisation_id}/webhooks/{webhook_id}", {
        headers,
        params: { path: { organisation_id: organisation, webhook_id: webhook } },
        body,
      }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function deleteWebhook(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, webhook] = ids(form);
  const page = organisationPath(lang, organisation, "settings/webhooks");
  const { refused } = await send(lang, page, (headers) =>
    api.DELETE("/organisations/{organisation_id}/webhooks/{webhook_id}", { headers, params: { path: { organisation_id: organisation, webhook_id: webhook } } }),
  );
  if (refused) return refused;
  redirect(page);
}

/** Sends a message again, or one to try it out if none is named. */
export async function sendToWebhook(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, webhook] = ids(form);
  const delivery = text(form, "delivery");
  const path = { organisation_id: organisation, webhook_id: webhook };
  const { refused } = await send(lang, organisationPath(lang, organisation, `settings/webhooks/${webhook}`), (headers) =>
    delivery
      ? api.POST("/organisations/{organisation_id}/webhooks/{webhook_id}/deliveries/{delivery_id}/send-again", { headers, params: { path: { ...path, delivery_id: delivery } } })
      : api.POST("/organisations/{organisation_id}/webhooks/{webhook_id}/test", { headers, params: { path } }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}
