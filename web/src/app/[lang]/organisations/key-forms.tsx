"use client";

import { useActionState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { addApiKey, deleteApiKey } from "@/lib/key-actions";
import { Confirm } from "../confirm";
import { Choice, ErrorMessage, Field, Hidden, Submit } from "../form-parts";
import { Copy } from "./copy";
import type { RoleOption } from "./forms";

type Props = { t: Dictionary; lang: Locale; organisation: string };

const DAYS = [30, 90, 180, 365];

export function AddKeyForm({ t, lang, organisation, roles }: Props & { roles: RoleOption[] }) {
  const [state, action, pending] = useActionState(addApiKey, {});
  const k = t.apiKeys;
  const { role = roles.some(({ key }) => key === "viewer") ? "viewer" : roles[0]?.key, days = "90" } = state.values ?? {};
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <Field name="name" label={k.name} hint={k.nameHint} state={state} />
      <Choice key={`role ${role}`} name="role" label={t.fields.role} defaultValue={role}>
        {roles.map(({ key, name }) => (
          <option key={key} value={key}>
            {name}
          </option>
        ))}
      </Choice>
      <Choice key={`days ${days}`} name="days" label={k.valid} defaultValue={days}>
        {DAYS.map((count) => (
          <option key={count} value={count}>
            {fill(k.days, { count: String(count) })}
          </option>
        ))}
      </Choice>
      <ErrorMessage state={state} />
      <Submit pending={pending}>{k.add}</Submit>
      {state.made && !pending && (
        <div className="animate-enter rounded-lg border border-line p-4">
          <Copy key={state.made.key} t={t} label={fill(k.made, { name: state.made.name })} value={state.made.key} hint={k.once} />
        </div>
      )}
    </form>
  );
}

export function DeleteKeyButton({ t, lang, organisation, id, name }: Props & { id: string; name: string }) {
  const [state, action, pending] = useActionState(deleteApiKey, {});
  const k = t.apiKeys;
  return (
    <Confirm button={k.remove} label={`${k.remove}: ${name}`} title={fill(k.removeTitle, { name })} text={k.removeText} cancel={t.members.cancel} state={state}>
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} />
        <input type="hidden" name="key" value={id} />
        <Submit pending={pending} variant="danger">
          {k.remove}
        </Submit>
      </form>
    </Confirm>
  );
}
