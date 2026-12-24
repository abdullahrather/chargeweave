"use client";

import { useActionState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Permission } from "@/lib/api/client";
import { deleteRole, saveRole } from "@/lib/role-actions";
import { Confirm } from "../confirm";
import { ErrorMessage, Field, Hidden, Submit } from "../form-parts";

type Props = { t: Dictionary; lang: Locale; organisation: string };
type OwnRole = { id: string; name: string; permissions: Permission[] };

/** `offered` is what the person asking may do, as nobody can give out more. */
export function RoleEditor({ t, lang, organisation, role, offered }: Props & { role?: OwnRole; offered: Permission[] }) {
  const [state, action, pending] = useActionState(saveRole, {});
  const chosen = state.values?.permissions?.split(" ") ?? role?.permissions ?? [];
  const o = t.ownRoles;
  return (
    <form action={action} className="flex flex-col gap-6" noValidate>
      <Hidden lang={lang} organisation={organisation} role={role?.id ?? ""} />
      <div className="max-w-sm">
        <Field name="name" label={o.name} initial={role?.name} state={state} />
      </div>
      <fieldset className="grid gap-3 sm:grid-cols-2">
        <legend className="mb-3 text-sm font-medium">{o.may}</legend>
        {offered.map((permission) => (
          <label key={permission} className="flex cursor-pointer items-start gap-3 rounded-lg border border-line p-3 has-checked:border-primary">
            <input
              key={state.values?.permissions}
              type="checkbox"
              name="permissions"
              value={permission}
              defaultChecked={chosen.includes(permission)}
              className="mt-1 accent-primary"
            />
            <span>
              <span className="block font-medium">{t.permissions[permission].name}</span>
              <span className="block text-sm text-muted">{t.permissions[permission].text}</span>
            </span>
          </label>
        ))}
      </fieldset>
      <ErrorMessage state={state} />
      <div>
        <Submit pending={pending}>{o.save}</Submit>
      </div>
    </form>
  );
}

export function DeleteRoleButton({ t, lang, organisation, role }: Props & { role: OwnRole }) {
  const [state, action, pending] = useActionState(deleteRole, {});
  const o = t.ownRoles;
  return (
    <Confirm button={o.remove} title={fill(o.removeTitle, { name: role.name })} text={o.removeText} cancel={o.cancel} state={state}>
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} role={role.id} />
        <Submit pending={pending} variant="danger">
          {o.remove}
        </Submit>
      </form>
    </Confirm>
  );
}
