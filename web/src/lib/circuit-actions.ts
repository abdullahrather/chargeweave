"use server";

import { refresh } from "next/cache";
import { api } from "./api/client";
import { readCents } from "./cents";
import { PHASES } from "./circuits";
import { localeOfForm, readLimit, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

export type MeterKeyForm = FormState & { key?: string };

/** What the API says no to when it isn't a number. */
const numberIn = (form: FormData, name: string) => readLimit(text(form, name)) ?? 0;
const amps = (form: FormData) => numberIn(form, "amps");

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

/** A battery on a circuit. Both numbers empty: there is none. */
export async function setBattery(_: FormState, form: FormData): Promise<FormState> {
  const { lang, id, back } = place(form);
  const values = { kwh: text(form, "kwh"), kw: text(form, "kw") };
  const battery = values.kwh.trim() || values.kw.trim() ? { kwh: numberIn(form, "kwh"), kw: numberIn(form, "kw") } : null;
  const path = { organisation_id: id, circuit_id: text(form, "circuit") };
  const { refused } = await send(
    lang,
    back,
    (headers) => api.PUT("/organisations/{organisation_id}/circuits/{circuit_id}/battery", { headers, params: { path }, body: { battery } }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values };
}

export async function replaceBatteryKey(_: MeterKeyForm, form: FormData): Promise<MeterKeyForm> {
  const { lang, id, back } = place(form);
  const path = { organisation_id: id, circuit_id: text(form, "circuit") };
  const { data, refused } = await send(lang, back, (headers) =>
    api.POST("/organisations/{organisation_id}/circuits/{circuit_id}/battery/key", { headers, params: { path } }),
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

/** How long cars stay at a site and what they need. Both empty: they don't wait for cheap electricity. */
export async function setStay(_: FormState, form: FormData): Promise<FormState> {
  const { lang, id, site, back } = place(form);
  const values = { hours: text(form, "hours"), kwh: text(form, "kwh") };
  const stay = values.hours.trim() || values.kwh.trim() ? { hours: numberIn(form, "hours"), kwh: numberIn(form, "kwh") } : null;
  const { refused } = await send(
    lang,
    back,
    (headers) => api.PUT("/organisations/{organisation_id}/sites/{site_id}/stay", { headers, params: { path: { organisation_id: id, site_id: site } }, body: { stay } }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values };
}

/** What electricity costs a site besides the exchange price, and what its solar power earns. */
export async function setTariff(_: FormState, form: FormData): Promise<FormState> {
  const { lang, id, site, back } = place(form);
  const values = { on_top: text(form, "on_top"), fed_in: text(form, "fed_in") };
  // The API says no to less than nothing.
  const body = { on_top: readCents(values.on_top) ?? -1, fed_in: readCents(values.fed_in) ?? -1 };
  const { refused } = await send(
    lang,
    back,
    (headers) => api.PUT("/organisations/{organisation_id}/sites/{site_id}/tariff", { headers, params: { path: { organisation_id: id, site_id: site } }, body }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values };
}

/** Whether guests can pay at a site, and how much they have to reserve for it. */
export async function setGuests(_: FormState, form: FormData): Promise<FormState> {
  const { lang, id, site } = place(form);
  const values = { reserve: text(form, "reserve") };
  // The API says no to nothing at all.
  const reserve = readLimit(values.reserve) === undefined ? 0 : readLimit(values.reserve)!;
  const { refused } = await send(
    lang,
    organisationPath(lang, id, `sites/${site}`),
    (headers) => api.PUT("/organisations/{organisation_id}/sites/{site_id}/guests", { headers, params: { path: { organisation_id: id, site_id: site } }, body: { reserve } }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values };
}

/** When the car of a session leaves and what it needs, or nothing: then it is as usual at the site. */
export async function setWish(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const path = { organisation_id: text(form, "organisation"), session_id: text(form, "session") };
  const values = { time: text(form, "time"), kwh: text(form, "kwh") };
  const wish = form.has("usual") ? null : { leaves_at: text(form, "leaves_at"), kwh: numberIn(form, "kwh") };
  const { refused } = await send(
    lang,
    organisationPath(lang, path.organisation_id, `sessions/${encodeURIComponent(path.session_id)}`),
    (headers) => api.PUT("/organisations/{organisation_id}/charging-sessions/{session_id}/wish", { headers, params: { path }, body: { wish } }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true, values };
}
