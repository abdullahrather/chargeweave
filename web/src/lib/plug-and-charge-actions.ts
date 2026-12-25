"use server";

import { refresh } from "next/cache";
import { api } from "./api/client";
import { localeOfForm, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

export async function turnPlugAndCharge(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const params = { path: { organisation_id: id } };
  const { refused } = await send(lang, organisationPath(lang, id, "stations/plug-and-charge"), (headers) =>
    text(form, "to") === "on"
      ? api.POST("/organisations/{organisation_id}/plug-and-charge", { headers, params })
      : api.DELETE("/organisations/{organisation_id}/plug-and-charge", { headers, params }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}
