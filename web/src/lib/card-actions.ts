"use server";

import { refresh } from "next/cache";
import { api, type Contract } from "./api/client";
import { localeOfForm, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

export type ContractState = FormState & { made?: { label: string; number: string; certificate: string; key: string; root: string } };

export async function addCard(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const values = { number: text(form, "number"), label: text(form, "label"), expires_at: text(form, "expires_at"), vehicle_id: text(form, "vehicle_id"), at_partners: text(form, "at_partners") };
  const { refused } = await send(
    lang,
    organisationPath(lang, id, "cards"),
    (headers) =>
      api.POST("/organisations/{organisation_id}/cards", {
        headers,
        params: { path: { organisation_id: id } },
        // The day chosen is the last one.
        body: { ...values, at_partners: values.at_partners === "yes", blocked: false, vehicle_id: values.vehicle_id || null, expires_at: values.expires_at ? `${values.expires_at}T23:59:59Z` : null },
      }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values: { label: values.label } };
}

/** Blocks or unblocks a card, gives it to a vehicle, or lets it charge at partners' stations. The rest comes along as it is. */
export async function changeCard(_: FormState, form: FormData): Promise<FormState> {
  const { lang, back, path } = cardOf(form);
  const body = {
    label: text(form, "label"),
    blocked: text(form, "blocked") === "yes",
    expires_at: text(form, "expires_at") || null,
    vehicle_id: text(form, "vehicle_id") || null,
    at_partners: text(form, "at_partners") === "yes",
  };
  const { refused } = await send(lang, back, (headers) =>
    api.PUT("/organisations/{organisation_id}/cards/{card_id}", { headers, params: { path }, body }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function deleteCard(_: FormState, form: FormData): Promise<FormState> {
  const { lang, back, path } = cardOf(form);
  const { refused } = await send(lang, back, (headers) =>
    api.DELETE("/organisations/{organisation_id}/cards/{card_id}", { headers, params: { path } }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function addContract(_: ContractState, form: FormData): Promise<ContractState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const values = { label: text(form, "label"), vehicle_id: text(form, "vehicle_id") };
  const { data, refused } = await send(
    lang,
    organisationPath(lang, id, "cards"),
    (headers) =>
      api.POST("/organisations/{organisation_id}/contracts", {
        headers,
        params: { path: { organisation_id: id } },
        body: { label: values.label, vehicle_id: values.vehicle_id || null },
      }),
    values,
  );
  if (!data) return refused ?? {};
  refresh();
  return { done: true, made: filesOf(data) };
}

export async function renewContract(_: ContractState, form: FormData): Promise<ContractState> {
  const { lang, back, path } = cardOf(form);
  const { data, refused } = await send(lang, back, (headers) =>
    api.POST("/organisations/{organisation_id}/contracts/{card_id}/renew", { headers, params: { path } }),
  );
  if (!data) return refused ?? {};
  refresh();
  return { done: true, made: filesOf(data) };
}

function filesOf({ card, certificate, key, root }: Contract) {
  return { label: card.label, number: card.number, certificate, key, root };
}

function cardOf(form: FormData) {
  const lang = localeOfForm(form);
  const path = { organisation_id: text(form, "organisation"), card_id: text(form, "card") };
  return { lang, path, back: organisationPath(lang, path.organisation_id, "cards") };
}
