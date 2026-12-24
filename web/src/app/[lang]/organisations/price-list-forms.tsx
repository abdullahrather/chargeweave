"use client";

import { useActionState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { PriceList } from "@/lib/api/client";
import { choosePriceList, deletePriceList, renamePriceList, withdrawPrices } from "@/lib/price-list-actions";
import { Confirm } from "../confirm";
import { Choice, Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";

type Props = { t: Dictionary; lang: Locale; organisation: string; list: Pick<PriceList, "id" | "name"> };
type Named = { id: string; name: string };

export function RenamePriceListForm({ t, lang, organisation, list }: Props) {
  const [state, action, pending] = useActionState(renamePriceList, {});
  return (
    <form action={action} className="flex flex-col gap-3" noValidate>
      <Hidden lang={lang} organisation={organisation} list={list.id} />
      <Field name="name" label={t.priceLists.name} initial={list.name} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {t.priceLists.rename}
      </Submit>
      {state.done && !pending && <Done>{t.priceLists.saved}</Done>}
    </form>
  );
}

export function DeletePriceListButton({ t, lang, organisation, list }: Props) {
  const [state, action, pending] = useActionState(deletePriceList, {});
  const p = t.priceLists;
  return (
    <Confirm button={p.deleteList} title={fill(p.deleteTitle, { name: list.name })} text={p.deleteText} cancel={t.members.cancel} state={state}>
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} list={list.id} />
        <Submit pending={pending} variant="danger">
          {p.deleteList}
        </Submit>
      </form>
    </Confirm>
  );
}

export function WithdrawButton({ t, lang, organisation, list, version }: Props & { version: string }) {
  const [state, action, pending] = useActionState(withdrawPrices, {});
  return (
    <form action={action} className="flex flex-col items-start gap-2">
      <Hidden lang={lang} organisation={organisation} list={list.id} version={version} />
      <Submit pending={pending} variant="secondary">
        {t.priceLists.withdraw}
      </Submit>
      <ErrorMessage state={state} />
    </form>
  );
}

export function MakeUsualButton({ t, lang, organisation, list }: Props) {
  const [state, action, pending] = useActionState(choosePriceList, {});
  return (
    <form action={action} className="flex flex-col items-start gap-2">
      <Hidden lang={lang} organisation={organisation} list={list.id} where="usual" />
      <Submit pending={pending} variant="secondary">
        {t.priceLists.makeUsual}
      </Submit>
      <ErrorMessage state={state} />
    </form>
  );
}

/** Takes the list away from a site or a station. */
export function UnchooseButton({ t, lang, organisation, list, where, name }: Props & { where: string; name: string }) {
  const [state, action, pending] = useActionState(choosePriceList, {});
  return (
    <form action={action}>
      <Hidden lang={lang} organisation={organisation} list={list.id} where={where} none="yes" />
      <button type="submit" disabled={pending} aria-label={fill(t.priceLists.unchoose, { name })} className="rounded px-1 text-muted transition-colors hover:text-danger">
        ✕
      </button>
      <ErrorMessage state={state} />
    </form>
  );
}

export function ChooseForm({ t, lang, organisation, list, sites, stations }: Props & { sites: Named[]; stations: Named[] }) {
  const [state, action, pending] = useActionState(choosePriceList, {});
  const p = t.priceLists;
  const options = (kind: string, ones: Named[]) =>
    ones.map(({ id, name }) => (
      <option key={id} value={`${kind} ${id}`}>
        {name}
      </option>
    ));
  return (
    <form action={action} className="flex flex-col gap-3">
      <Hidden lang={lang} organisation={organisation} list={list.id} />
      <Choice name="where" label={p.where}>
        {sites.length > 0 && <optgroup label={p.sites}>{options("site", sites)}</optgroup>}
        {stations.length > 0 && <optgroup label={p.stations}>{options("station", stations)}</optgroup>}
      </Choice>
      <Submit pending={pending} variant="secondary">
        {p.choose}
      </Submit>
      <ErrorMessage state={state} />
    </form>
  );
}
