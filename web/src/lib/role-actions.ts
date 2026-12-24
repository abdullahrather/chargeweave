"use server";

import { redirect } from "next/navigation";
import { api, type Permission } from "./api/client";
import { localeOfForm, text, type FormState } from "./form-state";
import { organisationPath } from "./organisations";
import { send } from "./send";

/** Adds a role, or changes the one there is. */
export async function saveRole(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, role, name] = ["organisation", "role", "name"].map((field) => text(form, field));
  const page = organisationPath(lang, organisation, "members/roles");
  const permissions = form.getAll("permissions") as Permission[];
  const body = { name, permissions };
  const { refused } = await send(
    lang,
    page,
    (headers) =>
      role
        ? api.PUT("/organisations/{organisation_id}/roles/{role_id}", { headers, params: { path: { organisation_id: organisation, role_id: role } }, body })
        : api.POST("/organisations/{organisation_id}/roles", { headers, params: { path: { organisation_id: organisation } }, body }),
    { name, permissions: permissions.join(" ") },
  );
  if (refused) return refused;
  redirect(page);
}

export async function deleteRole(_: FormState, form: FormData): Promise<FormState> {
  const lang = localeOfForm(form);
  const [organisation, role] = ["organisation", "role"].map((field) => text(form, field));
  const page = organisationPath(lang, organisation, "members/roles");
  const { refused } = await send(lang, page, (headers) =>
    api.DELETE("/organisations/{organisation_id}/roles/{role_id}", { headers, params: { path: { organisation_id: organisation, role_id: role } } }),
  );
  if (refused) return refused;
  redirect(page);
}
