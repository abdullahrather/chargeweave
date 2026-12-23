"use server";

import { refresh } from "next/cache";
import { api } from "./api/client";
import { PHASES } from "./circuits";
import { localeOfForm, readLimit, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

export type MeterKeyForm = FormState & { key?: string };

/** What the API says no to when it isn't a number. */
const amps = (form: FormData) => readLimit(text(form, "amps")) ?? 0;

function place(form: FormData) {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const site = text(form, "site");
  return { lang, id, site, back: organisationPath(lang, id, `sites/${encodeURIComponent(site)}/circuits`) };
}

export async function addCircuit(_: FormState, form: FormData): Promise<FormState> {
  const { lang, id, site, back } = place(form);
  const values = { name: text(form, "name"), amps: text(form, "amps"), parent: text(form, "parent") };
  const { refused } = await send(
    lang,
    back,
    (headers) =>
      api.POST("/organisations/{organisation_id}/sites/{site_id}/circuits", {
        headers,
        params: { path: { organisation_id: id, site_id: site } },
        body: { name: values.name, amps: amps(form), parent_id: values.parent || null },
      }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function changeCircuit(_: FormState, form: FormData): Promise<FormState> {
  const { lang, id, back } = place(form);
  const values = { name: text(form, "name"), amps: text(form, "amps") };
  const { refused } = await send(
    lang,
    back,
    (headers) =>
      api.PATCH("/organisations/{organisation_id}/circuits/{circuit_id}", {
        headers,
        params: { path: { organisation_id: id, circuit_id: text(form, "circuit") } },
        body: { name: values.name, amps: amps(form) },
      }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values };
}

export async function deleteCircuit(_: FormState, form: FormData): Promise<FormState> {
  const { lang, id, back } = place(form);
  const path = { organisation_id: id, circuit_id: text(form, "circuit") };
  const { refused } = await send(lang, back, (headers) =>
    api.DELETE("/organisations/{organisation_id}/circuits/{circuit_id}", { headers, params: { path } }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function setBuilding(_: FormState, form: FormData): Promise<FormState> {
  const { lang, id, back } = place(form);
  const values = { amps: text(form, "amps") };
  const { refused } = await send(
    lang,
    back,
    (headers) =>
      api.PUT("/organisations/{organisation_id}/circuits/{circuit_id}/building", {
        headers,
        params: { path: { organisation_id: id, circuit_id: text(form, "circuit") } },
        body: { amps: values.amps.trim() ? amps(form) : null },
      }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values };
}

export async function replaceMeterKey(_: MeterKeyForm, form: FormData): Promise<MeterKeyForm> {
  const { lang, id, back } = place(form);
  const path = { organisation_id: id, circuit_id: text(form, "circuit") };
  const { data, refused } = await send(lang, back, (headers) =>
    api.POST("/organisations/{organisation_id}/circuits/{circuit_id}/meter-key", { headers, params: { path } }),
  );
  if (!data) return refused ?? {};
  refresh();
  return { done: true, key: data.key };
}

export async function wireStation(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const path = { organisation_id: text(form, "organisation"), station_id: text(form, "station") };
  const values = { circuit: text(form, "circuit"), amps: text(form, "amps"), phases: text(form, "phases") };
  const phases = PHASES.find((phases) => phases === values.phases) ?? PHASES[0];
  const { refused } = await send(
    lang,
    organisationPath(lang, path.organisation_id, `stations/${encodeURIComponent(path.station_id)}`),
    (headers) =>
      api.PUT("/organisations/{organisation_id}/stations/{station_id}/wiring", {
        headers,
        params: { path },
        body: { wiring: values.circuit ? { circuit_id: values.circuit, amps: amps(form), phases } : null },
      }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values };
}
