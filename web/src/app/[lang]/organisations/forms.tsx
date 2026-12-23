"use client";

import { useActionState, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Role } from "@/lib/api/client";
import type { FormState } from "@/lib/form-state";
import { createOrganisation, invite, removeMember, renameOrganisation, revokeInvitation, setRole } from "@/lib/organisation-actions";
import { Done, ErrorMessage, Field, Submit } from "../form-parts";
import { buttonClass, inputClass } from "../styles";

type Props = { t: Dictionary; lang: Locale };
type InOrganisation = Props & { organisation: string };
const formClass = "flex flex-col gap-4";

function Hidden(values: Record<string, string>) {
  return Object.entries(values).map(([name, value]) => <input key={name} type="hidden" name={name} value={value} />);
}

function roles(t: Dictionary) {
  return Object.entries(t.roles) as [Role, { name: string; text: string }][];
}

export function CreateOrganisationForm({ t, lang }: Props) {
  const [state, action, pending] = useActionState(createOrganisation, {});
  return (
    <form action={action} className={formClass} noValidate>
      <Hidden lang={lang} />
      <Field name="name" label={t.organisations.name} autoComplete="organization" state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending}>{t.organisations.submit}</Submit>
    </form>
  );
}

export function RenameForm({ t, lang, organisation, name }: InOrganisation & { name: string }) {
  const [state, action, pending] = useActionState(renameOrganisation, {});
  return (
    <form action={action} className={formClass} noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <Field name="name" label={t.organisations.name} autoComplete="organization" initial={name} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending}>{t.settings.submit}</Submit>
      {state.done && !pending && <Done>{t.settings.done}</Done>}
    </form>
  );
}

export function InviteForm({ t, lang, organisation }: InOrganisation) {
  const [state, action, pending] = useActionState(invite, {});
  // A sent invitation empties the form for the next one.
  const shown = state.done ? {} : state;
  return (
    <form action={action} className={formClass} noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <Field name="email" label={t.fields.email} type="email" state={shown} />
      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1.5 text-sm font-medium">{t.fields.role}</legend>
        {roles(t).map(([role, { name, text }]) => (
          <label key={role} className="flex cursor-pointer items-start gap-3 rounded-lg border border-line p-3 has-checked:border-primary">
            <input type="radio" name="role" value={role} defaultChecked={role === (shown.values?.role ?? "viewer")} className="mt-1 accent-primary" />
            <span>
              <span className="block font-medium">{name}</span>
              <span className="block text-sm text-muted">{text}</span>
            </span>
          </label>
        ))}
      </fieldset>
      <ErrorMessage state={state} />
      <Submit pending={pending}>{t.members.inviteSubmit}</Submit>
      {state.done && !pending && <Done>{fill(t.members.invited, { email: state.values?.email ?? "" })}</Done>}
    </form>
  );
}

export function RevokeButton({ t, lang, organisation, invitation, email }: InOrganisation & { invitation: string; email: string }) {
  const [state, action, pending] = useActionState(revokeInvitation, {});
  return (
    <form action={action} className="flex flex-wrap items-center gap-2">
      <Hidden lang={lang} organisation={organisation} invitation={invitation} />
      <Submit pending={pending} variant="secondary" size="sm" label={fill(t.members.revokeOf, { email })}>
        {t.members.revoke}
      </Submit>
      <ErrorMessage state={state} />
    </form>
  );
}

/** Choosing a role doesn't change it yet: a button to save it appears. */
export function RoleForm({ t, lang, organisation, user, name, role }: InOrganisation & { user: string; name: string; role: Role }) {
  const [state, action, pending] = useActionState(setRole, {});
  const [chosen, setChosen] = useState(role);
  return (
    <form action={action} className="flex flex-wrap items-center gap-2">
      <Hidden lang={lang} organisation={organisation} user={user} />
      <select
        name="role"
        aria-label={fill(t.members.roleOf, { name })}
        value={chosen}
        onChange={(event) => setChosen(event.target.value as Role)}
        className={`${inputClass} !h-9 !w-auto text-sm`}
      >
        {roles(t).map(([value, { name }]) => (
          <option key={value} value={value}>
            {name}
          </option>
        ))}
      </select>
      {chosen !== role && (
        <Submit pending={pending} size="sm">
          {t.members.save}
        </Submit>
      )}
      <span role="status" className="text-sm text-success empty:hidden">
        {state.done && chosen === role ? t.members.saved : ""}
      </span>
      <ErrorMessage state={state} />
    </form>
  );
}

/** Removing a member, or leaving. Asks first. */
export function RemoveButton({ t, lang, organisation, user, name, self }: InOrganisation & { user: string; name: string; self: boolean }) {
  const [state, action, pending] = useActionState(removeMember, {});
  const m = t.members;
  return (
    <Confirm
      button={self ? m.leave : m.remove}
      label={self ? undefined : `${m.remove}: ${name}`}
      title={self ? m.leaveTitle : fill(m.removeTitle, { name })}
      text={self ? m.leaveText : m.removeText}
      cancel={m.cancel}
      state={state}
    >
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} user={user} leaving={self ? "yes" : ""} />
        <Submit pending={pending} variant="danger">
          {self ? m.leave : m.remove}
        </Submit>
      </form>
    </Confirm>
  );
}

function Confirm({
  button,
  label,
  title,
  text,
  cancel,
  state,
  children,
}: {
  button: string;
  label?: string;
  title: string;
  text: string;
  cancel: string;
  state: FormState;
  children: ReactNode;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    if (state.done) dialog.current?.close();
  }, [state]);
  return (
    <>
      <button type="button" aria-label={label} onClick={() => dialog.current?.showModal()} className={buttonClass("danger", "sm")}>
        {button}
      </button>
      <dialog
        ref={dialog}
        aria-labelledby={`${id}-title`}
        aria-describedby={`${id}-text`}
        className="m-auto w-full max-w-md rounded-xl border border-line bg-surface p-6 text-foreground shadow-lg backdrop:bg-black/50 open:animate-enter max-sm:max-w-[calc(100vw-2rem)]"
      >
        <div className="flex flex-col gap-4">
          <h2 id={`${id}-title`} className="text-xl font-semibold tracking-tight wrap-anywhere">
            {title}
          </h2>
          <p id={`${id}-text`} className="text-muted">
            {text}
          </p>
          <ErrorMessage state={state} />
          <div className="flex flex-wrap justify-end gap-3">
            <button type="button" onClick={() => dialog.current?.close()} className={buttonClass("secondary")}>
              {cancel}
            </button>
            {children}
          </div>
        </div>
      </dialog>
    </>
  );
}
