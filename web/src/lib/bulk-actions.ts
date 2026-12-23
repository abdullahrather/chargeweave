"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { api, type BulkOrder } from "./api/client";
import { localeOfForm, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

function orderOf(form: FormData): BulkOrder {
  const order = text(form, "order");
  if (order === "restart") return { kind: "restart", at_once: text(form, "at_once") === "on" };
  return { kind: "set_availability", available: order === "reopen", evse: null };
}

export async function tellStations(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const body = { command: orderOf(form), station_ids: text(form, "stations").split(" ").filter(Boolean) };
  const { data, refused } = await send(lang, organisationPath(lang, id, "stations/bulk"), (headers) =>
    api.POST("/organisations/{organisation_id}/bulk-commands", { headers, params: { path: { organisation_id: id } }, body }),
  );
  if (!data) return refused ?? {};
  redirect(organisationPath(lang, id, `stations/bulk/${data.id}`));
}

export async function stopBulk(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const path = { organisation_id: text(form, "organisation"), bulk_id: text(form, "bulk") };
  const { refused } = await send(lang, organisationPath(lang, path.organisation_id, `stations/bulk/${encodeURIComponent(path.bulk_id)}`), (headers) =>
    api.POST("/organisations/{organisation_id}/bulk-commands/{bulk_id}/stop", { headers, params: { path } }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}
