"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import type { Locale } from "@/i18n/locales";
import { api } from "./api/client";
import { localeOfForm, text, type FormState } from "./form-state";
import { send } from "./send";
import { modelPath } from "./station-settings";

export async function saveModelSettings(
  _: FormState,
  { lang, organisation, vendor, model, settings }: { lang: Locale; organisation: string; vendor: string; model: string; settings: { name: string; value: string }[] },
): Promise<FormState> {
  const page = modelPath(lang, organisation, vendor, model);
  const { refused } = await send(lang, page, (headers) =>
    api.PUT("/organisations/{organisation_id}/station-settings", { headers, params: { path: { organisation_id: organisation } }, body: { vendor, model, settings } }),
  );
  if (refused) return refused;
  redirect(page);
}

/** At one station, or at all of the model. */
export async function setSettingsBack(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, vendor, model, station] = ["organisation", "vendor", "model", "station"].map((field) => text(form, field));
  const { refused } = await send(lang, modelPath(lang, organisation, vendor, model), (headers) =>
    api.POST("/organisations/{organisation_id}/station-settings/set-back", {
      headers,
      params: { path: { organisation_id: organisation } },
      body: { vendor, model, station_id: station || null },
    }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}
