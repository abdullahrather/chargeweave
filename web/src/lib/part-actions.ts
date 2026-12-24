"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { lines, localeOfForm, readLimit, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

const partsPage = (lang: Locale, organisation: string) => organisationPath(lang, organisation, "tickets/parts");

/** Adds a part, or changes the one there is. */
export async function savePart(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, part] = ["organisation", "part"].map((field) => text(form, field));
  const values = { name: text(form, "name"), number: text(form, "number"), few: text(form, "few") };
  const few = readLimit(values.few);
  if (few === undefined) return { fields: { few: getDictionary(lang).reasons.invalid }, values };
  const body = { name: values.name, number: values.number || null, few };
  const page = partsPage(lang, organisation);
  const { data, refused } = await send(
    lang,
    page,
    (headers) =>
      part
        ? api.PUT("/organisations/{organisation_id}/parts/{part_id}", { headers, params: { path: { organisation_id: organisation, part_id: part } }, body })
        : api.POST("/organisations/{organisation_id}/parts", { headers, params: { path: { organisation_id: organisation } }, body }),
    values,
  );
  if (refused) return refused;
  if (!part) redirect(`${page}/${data!.id}`);
  refresh();
  return { done: true };
}

export async function deletePart(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, part] = ["organisation", "part"].map((field) => text(form, field));
  const page = partsPage(lang, organisation);
  const { refused } = await send(lang, page, (headers) =>
    api.DELETE("/organisations/{organisation_id}/parts/{part_id}", { headers, params: { path: { organisation_id: organisation, part_id: part } } }),
  );
  if (refused) return refused;
  redirect(page);
}

/** Adds a place, or renames the one there is. */
export async function savePlace(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, place, name] = ["organisation", "place", "name"].map((field) => text(form, field));
  const body = { name };
  const { refused } = await send(
    lang,
    partsPage(lang, organisation),
    (headers) =>
      place
        ? api.PUT("/organisations/{organisation_id}/part-places/{place_id}", { headers, params: { path: { organisation_id: organisation, place_id: place } }, body })
        : api.POST("/organisations/{organisation_id}/part-places", { headers, params: { path: { organisation_id: organisation } }, body }),
    { name },
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function deletePlace(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, place] = ["organisation", "place"].map((field) => text(form, field));
  const { refused } = await send(lang, partsPage(lang, organisation), (headers) =>
    api.DELETE("/organisations/{organisation_id}/part-places/{place_id}", { headers, params: { path: { organisation_id: organisation, place_id: place } } }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function movePart(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, part, kind, place, to] = ["organisation", "part", "kind", "place", "to"].map((field) => text(form, field));
  const values = { count: text(form, "count"), note: lines(form, "note") };
  const count = readLimit(values.count);
  if (count === undefined || count === null || (count === 0 && kind !== "counted")) {
    return { fields: { count: getDictionary(lang).reasons.invalid }, values };
  }
  const { refused } = await send(
    lang,
    partsPage(lang, organisation),
    (headers) =>
      api.PUT("/organisations/{organisation_id}/part-movements/{movement_id}", {
        headers,
        params: { path: { organisation_id: organisation, movement_id: crypto.randomUUID() } },
        body: {
          kind: kind as "arrived" | "moved" | "removed" | "counted",
          part_id: part,
          place_id: place,
          to_place_id: kind === "moved" ? to : null,
          count,
          note: values.note || null,
        },
      }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

const ticketPage = (lang: Locale, organisation: string, ticket: string) => organisationPath(lang, organisation, `tickets/${encodeURIComponent(ticket)}`);

/** Notes that a ticket used a part. */
export async function usePartOnTicket(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, ticket, part, place] = ["organisation", "ticket", "part", "place"].map((field) => text(form, field));
  const values = { count: text(form, "count") };
  const count = readLimit(values.count);
  if (!count) return { fields: { count: getDictionary(lang).reasons.invalid }, values };
  const { refused } = await send(
    lang,
    ticketPage(lang, organisation, ticket),
    (headers) =>
      api.PUT("/organisations/{organisation_id}/tickets/{ticket_id}/parts/{use_id}", {
        headers,
        params: { path: { organisation_id: organisation, ticket_id: ticket, use_id: crypto.randomUUID() } },
        body: { part_id: part, place_id: place, count },
      }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function giveBackPart(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, ticket, use] = ["organisation", "ticket", "use"].map((field) => text(form, field));
  const { refused } = await send(lang, ticketPage(lang, organisation, ticket), (headers) =>
    api.DELETE("/organisations/{organisation_id}/tickets/{ticket_id}/parts/{use_id}", {
      headers,
      params: { path: { organisation_id: organisation, ticket_id: ticket, use_id: use } },
    }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}
