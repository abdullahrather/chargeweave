"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { api } from "./api/client";
import { readWaves } from "./firmware-progress";
import { localeOfForm, readLimit, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

export async function startFirmwareCampaign(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const { reasons } = getDictionary(lang);
  const id = text(form, "organisation");
  const names = ["model", "version", "address", "waves", "wait_hours", "most_failures"];
  const values = Object.fromEntries(names.map((name) => [name, text(form, name)]));
  const [vendor, model] = JSON.parse(values.model) as [string, string];
  const waves = readWaves(values.waves);
  const hours = readLimit(values.wait_hours);
  const failures = readLimit(values.most_failures);
  const fields = {
    ...(!values.version.trim() && { version: reasons.required }),
    ...(!values.address.trim() && { address: reasons.required }),
    ...(!waves && { waves: values.waves.trim() ? reasons.invalid : reasons.required }),
    ...(hours == null && { wait_hours: hours === null ? reasons.required : reasons.invalid }),
    ...(failures == null && { most_failures: failures === null ? reasons.required : reasons.invalid }),
  };
  if (!waves || hours == null || failures == null || Object.keys(fields).length) return { fields, values };
  const body = { vendor, model, version: values.version, address: values.address.trim(), waves, wait_hours: hours, most_failures: failures };
  const page = organisationPath(lang, id, "stations/firmware");
  const { data, refused } = await send(
    lang,
    page,
    (headers) => api.POST("/organisations/{organisation_id}/firmware-campaigns", { headers, params: { path: { organisation_id: id } }, body }),
    values,
  );
  if (!data) return refused ?? {};
  redirect(`${page}/${data.id}`);
}

const CHANGES = ["pause", "go_on", "try_again", "stop"] as const;
export type FirmwareChange = (typeof CHANGES)[number];

export async function changeFirmwareCampaign(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const path = { organisation_id: text(form, "organisation"), campaign_id: text(form, "campaign") };
  const change = CHANGES.find((change) => change === text(form, "do"));
  if (!change) return { error: getDictionary(lang).errors.generic };
  const { refused } = await send(lang, organisationPath(lang, path.organisation_id, `stations/firmware/${encodeURIComponent(path.campaign_id)}`), (headers) =>
    api.POST("/organisations/{organisation_id}/firmware-campaigns/{campaign_id}/changes", { headers, params: { path }, body: { do: change } }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}
