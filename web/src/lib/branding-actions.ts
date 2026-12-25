"use server";

import { refresh } from "next/cache";
import { getDictionary } from "@/i18n/dictionaries";
import { api } from "./api/client";
import { localeOfForm, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

export async function setColour(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const values = { colour: text(form, "colour").trim() };
  const colour = form.has("usual") ? null : values.colour;
  const { refused } = await send(
    lang,
    organisationPath(lang, id, "settings/branding"),
    (headers) => api.PUT("/organisations/{organisation_id}/branding/colour", { headers, params: { path: { organisation_id: id } }, body: { colour } }),
    values,
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}

export async function setLogo(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const logo = form.get("logo");
  const { problems } = getDictionary(lang).branding;
  if (!(logo instanceof Blob) || logo.size === 0) return { error: problems.no_logo };
  let code = "";
  const { refused } = await send(lang, organisationPath(lang, id, "settings/branding"), async (headers) => {
    const answer = await api.PUT("/organisations/{organisation_id}/branding/logo", {
      headers: { ...headers, "Content-Type": logo.type },
      params: { path: { organisation_id: id } },
      body: "",
      bodySerializer: () => logo,
    });
    code = answer.error?.code ?? "";
    return answer;
  });
  const known: Record<string, string> = problems;
  if (refused) return known[code] ? { error: known[code] } : refused;
  refresh();
  return { done: true };
}

export async function deleteLogo(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const id = text(form, "organisation");
  const { refused } = await send(lang, organisationPath(lang, id, "settings/branding"), (headers) =>
    api.DELETE("/organisations/{organisation_id}/branding/logo", { headers, params: { path: { organisation_id: id } } }),
  );
  if (refused) return refused;
  refresh();
  return { done: true };
}
