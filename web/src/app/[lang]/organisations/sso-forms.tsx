"use client";

import { useActionState, useState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Sso, SsoDomain } from "@/lib/api/client";
import { roleKey } from "@/lib/roles";
import { addDomain, checkDomain, deleteDomain, deleteProvider, requireSso, saveProvider, startSso } from "@/lib/sso-actions";
import { Confirm } from "../confirm";
import { Choice, Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";
import { Copy } from "./copy";
import type { RoleOption } from "./forms";

type Props = { t: Dictionary; lang: Locale; organisation: string };

export function AddDomainForm({ t, lang, organisation }: Props) {
  const [state, action, pending] = useActionState(addDomain, {});
  return (
    <form action={action} className="flex max-w-sm flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <Field name="domain" label={t.sso.domain} hint={t.sso.domainHint} state={state} />
      <ErrorMessage state={state} />
      <div>
        <Submit pending={pending} variant="secondary">
          {t.sso.addDomain}
        </Submit>
      </div>
    </form>
  );
}

export function Domain({ t, lang, organisation, domain }: Props & { domain: SsoDomain }) {
  const s = t.sso;
  const [checked, check, checking] = useActionState(checkDomain, {});
  const [deleted, remove, removing] = useActionState(deleteDomain, {});
  const ids = <Hidden lang={lang} organisation={organisation} domain={domain.id} />;
  return (
    <li className="flex flex-col gap-4 px-5 py-4">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <div className="flex min-w-0 flex-1 basis-48 flex-col gap-0.5">
          <span className="font-medium wrap-anywhere">{domain.domain}</span>
          <span className={`text-sm ${domain.proven_at ? "text-success" : "text-muted"}`}>{domain.proven_at ? s.proven : s.notProven}</span>
        </div>
        <Confirm
          button={s.deleteDomain}
          label={`${s.deleteDomain}: ${domain.domain}`}
          title={fill(s.deleteDomainTitle, { domain: domain.domain })}
          text={s.deleteDomainText}
          cancel={t.members.cancel}
          state={deleted}
        >
          <form action={remove}>
            {ids}
            <Submit pending={removing} variant="danger">
              {s.deleteDomain}
            </Submit>
          </form>
        </Confirm>
      </div>
      {!domain.proven_at && (
        <form action={check} className="flex flex-col gap-4">
          {ids}
          <p className="text-sm">{fill(s.record, { domain: domain.domain })}</p>
          <Copy t={t} label={s.recordName} value={domain.record_name} />
          <Copy t={t} label={s.recordText} value={domain.record_text} hint={s.recordHint} />
          <ErrorMessage state={checked} />
          <div>
            <Submit pending={checking} size="sm" label={`${s.check}: ${domain.domain}`}>
              {s.check}
            </Submit>
          </div>
        </form>
      )}
    </li>
  );
}

export function ProviderForm({ t, lang, organisation, sso, roles }: Props & { sso: Sso; roles: RoleOption[] }) {
  const s = t.sso;
  const { provider } = sso;
  const [kind, setKind] = useState(provider?.kind ?? "oidc");
  const same = provider?.kind === kind;
  const [state, action, pending] = useActionState(saveProvider, {});
  const role = state.values?.role ?? (provider?.new_people ? roleKey(provider.new_people) : "");
  return (
    <form action={action} className="flex max-w-lg flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <Choice name="kind" label={s.kind} value={kind} onChange={(event) => setKind(event.target.value as typeof kind)}>
        <option value="oidc">{s.kinds.oidc}</option>
        <option value="saml">{s.kinds.saml}</option>
      </Choice>
      {kind === "saml" ? (
        <>
          <Copy key="saml" t={t} label={s.samlUrl} value={sso.saml_url} hint={s.samlUrlHint} />
          <Field name="metadata" label={s.metadata} hint={s.metadataHint} lines={4} initial={provider?.metadata_url ?? provider?.metadata_text ?? undefined} state={state} />
        </>
      ) : (
        <>
          <Copy key="oidc" t={t} label={s.redirect} value={sso.redirect_url} hint={s.redirectHint} />
          <Field name="issuer" label={s.issuer} hint={s.issuerHint} initial={same ? provider?.issuer : undefined} state={state} />
          <Field name="client_id" label={s.clientId} initial={provider?.client_id ?? undefined} state={state} />
          <Field name="client_secret" label={s.clientSecret} type="password" hint={same ? s.keepSecret : undefined} optional={same} state={state} />
        </>
      )}
      <Choice key={role} name="role" label={s.newPeople} hint={s.newPeopleHint} defaultValue={role}>
        <option value="">{s.nobodyNew}</option>
        {roles.map(({ key, name }) => (
          <option key={key} value={key}>
            {name}
          </option>
        ))}
      </Choice>
      <ErrorMessage state={state} />
      <div>
        <Submit pending={pending}>{s.save}</Submit>
      </div>
      {state.done && !pending && <Done>{s.saved}</Done>}
    </form>
  );
}

export function EndSsoButton({ t, lang, organisation }: Props) {
  const s = t.sso;
  const [state, action, pending] = useActionState(deleteProvider, {});
  return (
    <Confirm button={s.end} title={s.endTitle} text={s.endText} cancel={t.members.cancel} state={state}>
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} />
        <Submit pending={pending} variant="danger">
          {s.end}
        </Submit>
      </form>
    </Confirm>
  );
}

/** Goes there with the person's own address, and comes back to this page. */
export function TrySsoForm({ t, lang, email, next }: { t: Dictionary; lang: Locale; email: string; next: string }) {
  const [state, action, pending] = useActionState(startSso, {});
  return (
    <form action={action} className="flex max-w-lg flex-col items-start gap-4">
      <Hidden lang={lang} email={email} next={next} />
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {t.sso.tryButton}
      </Submit>
    </form>
  );
}

export function RequireSsoForm({ t, lang, organisation, required }: Props & { required: boolean }) {
  const [state, action, pending] = useActionState(requireSso, {});
  return (
    <form action={action} className="flex max-w-lg flex-col items-start gap-4">
      <Hidden lang={lang} organisation={organisation} required={required ? "no" : "yes"} />
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {required ? t.sso.turnOff : t.sso.turnOn}
      </Submit>
    </form>
  );
}
