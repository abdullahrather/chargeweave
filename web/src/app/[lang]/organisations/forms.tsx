"use client";

import { useActionState, useState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { components } from "@/lib/api/schema";
import { acceptUnknownCards, createOrganisation, forgetDrivers, invite, removeMember, renameOrganisation, revokeInvitation, setInvoiceDetails, setRole } from "@/lib/organisation-actions";
import { Confirm } from "../confirm";
import { Choice, Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";
import { inputClass } from "../styles";

type Props = { t: Dictionary; lang: Locale };
type InOrganisation = Props & { organisation: string };
const formClass = "flex flex-col gap-4";

/** A role to choose from. `key` is what the form sends. */
export type RoleOption = { key: string; name: string; text: string };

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

export function UnknownCardsForm({ t, lang, organisation, accepted }: InOrganisation & { accepted: boolean }) {
  const [state, action, pending] = useActionState(acceptUnknownCards, {});
  return (
    <form action={action} className={formClass}>
      <Hidden lang={lang} organisation={organisation} />
      <label className="flex cursor-pointer items-start gap-3 rounded-lg border border-line p-3 has-checked:border-primary">
        <input key={String(accepted)} type="checkbox" name="accept" value="yes" defaultChecked={accepted} className="mt-1 accent-primary" />
        <span>
          <span className="block font-medium">{t.settings.unknownCards}</span>
          <span className="block text-sm text-muted">{t.settings.unknownCardsText}</span>
        </span>
      </label>
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {t.settings.save}
      </Submit>
      {state.done && !pending && <Done>{t.settings.saved}</Done>}
    </form>
  );
}

export function DriversForm({ t, lang, organisation, after }: InOrganisation & { after: number | null }) {
  const [state, action, pending] = useActionState(forgetDrivers, {});
  const s = t.settings;
  // A program may have chosen something else.
  const months = [...new Set([3, 6, 12, 24, 36, 60, after ?? 24])].sort((one, other) => one - other);
  return (
    <form action={action} className={formClass}>
      <Hidden lang={lang} organisation={organisation} />
      <Choice key={after} name="months" label={s.driversAfter} defaultValue={after ?? ""}>
        {months.map((count) => (
          <option key={count} value={count}>
            {fill(s.months, { months: String(count) })}
          </option>
        ))}
        <option value="">{s.never}</option>
      </Choice>
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {s.save}
      </Submit>
      {state.done && !pending && <Done>{s.saved}</Done>}
    </form>
  );
}

export function InvoiceDetailsForm({ t, lang, organisation, details }: InOrganisation & { details: components["schemas"]["InvoiceDetailsIO"] | null }) {
  const [state, action, pending] = useActionState(setInvoiceDetails, {});
  const i = t.invoices;
  return (
    <form action={action} className={formClass} noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <Field name="name" label={i.name} autoComplete="organization" initial={details?.name} state={state} />
      <Field name="address" label={i.address} lines={3} initial={details?.address} state={state} />
      <Field name="tax_number" label={i.taxNumber} initial={details?.tax_number} state={state} />
      <Field name="prefix" label={i.prefix} hint={i.prefixHint} optional initial={details?.prefix} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {t.settings.save}
      </Submit>
      {state.done && !pending && <Done>{t.settings.saved}</Done>}
    </form>
  );
}

export function InviteForm({ t, lang, organisation, roles }: InOrganisation & { roles: RoleOption[] }) {
  const [state, action, pending] = useActionState(invite, {});
  // A sent invitation empties the form for the next one.
  const shown = state.done ? {} : state;
  const usual = roles.some(({ key }) => key === "viewer") ? "viewer" : roles[0]?.key;
  return (
    <form action={action} className={formClass} noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <Field name="email" label={t.fields.email} type="email" state={shown} />
      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1.5 text-sm font-medium">{t.fields.role}</legend>
        {roles.map(({ key, name, text }) => (
          <label key={key} className="flex cursor-pointer items-start gap-3 rounded-lg border border-line p-3 has-checked:border-primary">
            <input type="radio" name="role" value={key} defaultChecked={key === (shown.values?.role ?? usual)} className="mt-1 accent-primary" />
            <span className="wrap-anywhere">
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
export function RoleForm({ t, lang, organisation, user, name, role, roles }: InOrganisation & { user: string; name: string; role: string; roles: RoleOption[] }) {
  const [state, action, pending] = useActionState(setRole, {});
  const [chosen, setChosen] = useState(role);
  return (
    <form action={action} className="flex flex-wrap items-center gap-2">
      <Hidden lang={lang} organisation={organisation} user={user} />
      <select
        name="role"
        aria-label={fill(t.members.roleOf, { name })}
        value={chosen}
        onChange={(event) => setChosen(event.target.value)}
        className={`${inputClass} !h-9 !w-auto max-w-56 text-sm`}
      >
        {roles.map(({ key, name }) => (
          <option key={key} value={key}>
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
