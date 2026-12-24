"use server";

import { defaultLocale, hasLocale } from "@/i18n/locales";
import { api, type CommandStatus, type PartnerCommand, type PartnerCommandStatus } from "./api/client";
import type { FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";
import type { Told } from "./station-actions";

const STATUS: Record<PartnerCommandStatus, CommandStatus> = { waiting: "waiting", done: "accepted", refused: "rejected", unanswered: "unanswered" };

/** Has a partner do something at its station. What becomes of it is asked for with partnerCommandResult. */
export async function tellPartner(locale: string, organisation: string, command: PartnerCommand): Promise<Told> {
  const lang = hasLocale(locale) ? locale : defaultLocale;
  const { data, refused } = await send(lang, organisationPath(lang, organisation, "sessions/partners"), (headers) =>
    api.POST("/organisations/{organisation_id}/partner-commands", { headers, params: { path: { organisation_id: organisation } }, body: command }),
  );
  return toldOf(data, refused);
}

export async function partnerCommandResult(locale: string, organisation: string, id: string): Promise<Told> {
  const lang = hasLocale(locale) ? locale : defaultLocale;
  const path = { organisation_id: organisation, order_id: id };
  const { data, refused } = await send(lang, organisationPath(lang, organisation, "sessions/partners"), (headers) =>
    api.GET("/organisations/{organisation_id}/partner-commands/{order_id}", { headers, params: { path } }),
  );
  return toldOf(data, refused);
}

function toldOf(data: { id: string; status: PartnerCommandStatus; answer: string | null; message: string | null } | undefined, refused?: FormState): Told {
  if (!data) return { error: refused?.error ?? Object.values(refused?.fields ?? {})[0] ?? "" };
  // What a partner says while we wait isn't the end of it.
  return { id: data.id, status: STATUS[data.status], answer: data.answer, message: data.message };
}
