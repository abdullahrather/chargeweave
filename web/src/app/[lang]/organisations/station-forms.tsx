"use client";

import Link from "next/link";
import { useActionState, useState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Site, Station } from "@/lib/api/client";
import { PLUGS } from "@/lib/guest-map";
import type { Position } from "@/lib/map";
import { addStation, deleteSite, deleteStation, renameStation, replacePassword, saveSite, setOutlet } from "@/lib/station-actions";
import { Confirm } from "../confirm";
import { Choice, Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";
import { buttonClass } from "../styles";
import { Copy } from "./copy";
import { PositionField } from "./position-field";

type Props = { t: Dictionary; lang: Locale; organisation: string };
type OfStation = Props & { station: string; name: string };
const formClass = "flex flex-col gap-4";

/** `around` are the other sites: a new one is probably not far from them. */
export function SiteForm({ t, lang, organisation, site, around }: Props & { site?: Site; around: Position[] }) {
  const [state, action, pending] = useActionState(saveSite, {});
  return (
    <form action={action} className={formClass} noValidate>
      <Hidden lang={lang} organisation={organisation} site={site?.id ?? ""} />
      <Field name="name" label={t.sites.name} initial={site?.name} state={state} />
      <Field name="address" label={t.sites.address} initial={site?.address} state={state} />
      <PositionField t={t} site={site} around={around} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending}>{site ? t.sites.save : t.sites.submit}</Submit>
      {state.done && !pending && <Done>{t.sites.saved}</Done>}
    </form>
  );
}

export function DeleteSiteButton({ t, lang, organisation, site }: Props & { site: Site }) {
  const [state, action, pending] = useActionState(deleteSite, {});
  return (
    <Confirm button={t.sites.remove} title={fill(t.sites.removeTitle, { name: site.name })} text={t.sites.removeText} cancel={t.members.cancel} state={state}>
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} site={site.id} />
        <Submit pending={pending} variant="danger">
          {t.sites.remove}
        </Submit>
      </form>
    </Confirm>
  );
}

export function AddStationForm({ t, lang, organisation, site, address }: Props & { site: string; address: string }) {
  const [state, action, pending] = useActionState(addStation, {});
  const s = t.stations;
  if (state.added) {
    const { id, name, identity, password } = state.added;
    return (
      <section className="flex animate-enter flex-col gap-5">
        <div role="status" className="flex flex-col gap-1">
          <h2 className="text-lg font-semibold tracking-tight wrap-anywhere">{fill(s.added, { name })}</h2>
          <p className="text-muted">{s.addedText}</p>
        </div>
        <Copy t={t} label={s.address} value={address} hint={s.addressHint} />
        <Copy t={t} label={s.identity} value={identity} />
        <Copy t={t} label={s.password} value={password} />
        <Link href={`/${lang}/organisations/${organisation}/stations/${id}`} className={buttonClass()}>
          {s.open}
        </Link>
      </section>
    );
  }
  return (
    <form action={action} className={formClass} noValidate>
      <Hidden lang={lang} organisation={organisation} site={site} />
      <Field name="name" label={s.name} state={state} />
      <Field name="identity" label={s.identity} hint={s.identityHint} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending}>{s.submit}</Submit>
    </form>
  );
}

export function RenameStationForm({ t, lang, organisation, station, name }: OfStation) {
  const [state, action, pending] = useActionState(renameStation, {});
  return (
    <form action={action} className={formClass} noValidate>
      <Hidden lang={lang} organisation={organisation} station={station} />
      <Field name="name" label={t.stations.name} initial={name} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {t.stations.rename}
      </Submit>
      {state.done && !pending && <Done>{t.stations.renamed}</Done>}
    </form>
  );
}

/** What drivers see on the public map. */
export function OutletForm({ t, lang, organisation, station }: Props & { station: Station }) {
  const [state, action, pending] = useActionState(setOutlet, {});
  const [plug, setPlug] = useState<string>(station.outlet?.plug ?? "");
  const m = t.publicMap;
  return (
    <form action={action} className={formClass} noValidate>
      <Hidden lang={lang} organisation={organisation} station={station.id} />
      <Choice name="plug" label={m.plug} hint={m.outletHint} value={plug} onChange={(event) => setPlug(event.target.value)}>
        <option value="">{m.notStated}</option>
        {PLUGS.map((plug) => (
          <option key={plug} value={plug}>
            {m.plugs[plug]}
          </option>
        ))}
      </Choice>
      {plug && <Field name="kilowatts" label={m.kilowatts} inputMode="decimal" initial={station.outlet ? String(station.outlet.kilowatts).replace(".", lang === "de" ? "," : ".") : ""} state={state} />}
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {m.saveOutlet}
      </Submit>
      {state.done && !pending && <Done>{t.sites.saved}</Done>}
    </form>
  );
}

export function NewPasswordButton({ t, lang, organisation, station, name }: OfStation) {
  const [state, action, pending] = useActionState(replacePassword, {});
  const s = t.stations;
  return (
    <>
      <Confirm button={s.newPassword} title={fill(s.newPasswordTitle, { name })} text={s.newPasswordText} cancel={t.members.cancel} state={state} variant="secondary">
        <form action={action}>
          <Hidden lang={lang} organisation={organisation} station={station} />
          <Submit pending={pending}>{s.newPassword}</Submit>
        </form>
      </Confirm>
      {state.password && (
        <div className="w-full animate-enter">
          <Copy key={state.password} t={t} label={s.newPasswordDone} value={state.password} />
        </div>
      )}
    </>
  );
}

export function RemoveStationButton({ t, lang, organisation, station, name }: OfStation) {
  const [state, action, pending] = useActionState(deleteStation, {});
  const s = t.stations;
  return (
    <Confirm button={s.remove} title={fill(s.removeTitle, { name })} text={s.removeText} cancel={t.members.cancel} state={state}>
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} station={station} />
        <Submit pending={pending} variant="danger">
          {s.remove}
        </Submit>
      </form>
    </Confirm>
  );
}
