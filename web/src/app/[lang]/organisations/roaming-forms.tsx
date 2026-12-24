"use client";

import { useActionState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Partner, Site } from "@/lib/api/client";
import { endPartner, invitePartner, joinPartner, setRoaming, shareSite } from "@/lib/roaming-actions";
import { Confirm } from "../confirm";
import { Choice, Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";
import { Copy } from "./copy";

type Props = { t: Dictionary; lang: Locale; organisation: string };

export function RoamingPartyForm({ t, lang, organisation, party }: Props & { party: { country: string; party: string } | null }) {
  const [state, action, pending] = useActionState(setRoaming, {});
  const r = t.roaming;
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <div className="grid gap-4 sm:grid-cols-2">
        <Field name="country" label={r.country} hint={r.countryHint} initial={party?.country} state={state} />
        <Field name="party" label={r.party} hint={r.partyHint} initial={party?.party} state={state} />
      </div>
      <ErrorMessage state={state} />
      <Submit pending={pending} variant={party ? "secondary" : "primary"}>
        {r.save}
      </Submit>
      {state.done && !pending && <Done>{t.settings.saved}</Done>}
    </form>
  );
}

export function InvitePartnerForm({ t, lang, organisation }: Props) {
  const [state, action, pending] = useActionState(invitePartner, {});
  const r = t.roaming;
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <Field name="name" label={r.name} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending}>{r.invite}</Submit>
      {state.invitation && !pending && (
        <div className="flex animate-enter flex-col gap-4 rounded-lg border border-line p-4">
          <p className="wrap-anywhere">{fill(r.handOver, { name: state.invitation.name })}</p>
          <Copy key={`${state.invitation.token} url`} t={t} label={r.url} value={state.invitation.url} />
          <Copy key={state.invitation.token} t={t} label={r.token} value={state.invitation.token} hint={r.tokenOnce} />
        </div>
      )}
    </form>
  );
}

export function JoinPartnerForm({ t, lang, organisation }: Props) {
  const [state, action, pending] = useActionState(joinPartner, {});
  const r = t.roaming;
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <Field name="name" label={r.name} state={state} />
      <Field name="url" label={r.url} hint={r.urlHint} type="url" state={state} />
      <Field name="token" label={r.token} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending}>{r.join}</Submit>
      {state.done && !pending && <Done>{r.joined}</Done>}
    </form>
  );
}

export function EndPartnerButton({ t, lang, organisation, partner }: Props & { partner: Partner }) {
  const [state, action, pending] = useActionState(endPartner, {});
  const r = t.roaming;
  const connected = partner.state === "connected";
  const button = connected ? r.end : r.remove;
  const { name } = partner;
  return (
    <Confirm
      button={button}
      label={`${button}: ${name}`}
      title={fill(connected ? r.endTitle : r.removeTitle, { name })}
      text={connected ? r.endText : r.removeText}
      cancel={t.members.cancel}
      state={state}
      variant={connected ? "danger" : "secondary"}
    >
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} partner={partner.id} />
        <Submit pending={pending} variant="danger">
          {button}
        </Submit>
      </form>
    </Confirm>
  );
}

/** Those that the API takes, and what the browser knows them by. */
const COUNTRIES = {
  AUT: "AT",
  BEL: "BE",
  CHE: "CH",
  CZE: "CZ",
  DEU: "DE",
  DNK: "DK",
  FRA: "FR",
  ITA: "IT",
  LIE: "LI",
  LUX: "LU",
  NLD: "NL",
  NOR: "NO",
  POL: "PL",
  SWE: "SE",
} satisfies Record<NonNullable<Site["roaming"]>["country"], string>;

export function ShareSiteForm({ t, lang, organisation, site }: Props & { site: Site }) {
  const [state, action, pending] = useActionState(shareSite, {});
  const r = t.roaming;
  const { roaming } = site;
  const names = new Intl.DisplayNames(lang, { type: "region" });
  const countries = Object.entries(COUNTRIES)
    .map(([code, short]) => ({ code, name: names.of(short) ?? code }))
    .sort((one, other) => one.name.localeCompare(other.name, lang));
  const country = state.values?.country ?? roaming?.country ?? "DEU";
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} site={site.id} />
      <Field name="street" label={r.street} initial={roaming?.street} state={state} />
      <div className="grid gap-4 sm:grid-cols-2">
        <Field name="postal_code" label={r.postalCode} initial={roaming?.postal_code} state={state} />
        <Field name="city" label={r.city} initial={roaming?.city} state={state} />
      </div>
      <Choice key={country} name="country" label={r.country} defaultValue={country}>
        {countries.map(({ code, name }) => (
          <option key={code} value={code}>
            {name}
          </option>
        ))}
      </Choice>
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {roaming ? r.save : r.shareNow}
      </Submit>
      {state.done && !pending && roaming && <Done>{r.isShared}</Done>}
    </form>
  );
}

export function UnshareSiteButton({ t, lang, organisation, site }: Props & { site: Site }) {
  const [state, action, pending] = useActionState(shareSite, {});
  const r = t.roaming;
  return (
    <form action={action} className="flex flex-col items-start gap-3">
      <Hidden lang={lang} organisation={organisation} site={site.id} stop="yes" />
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary" size="sm">
        {r.unshare}
      </Submit>
    </form>
  );
}
