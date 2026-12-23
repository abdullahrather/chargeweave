"use client";

import { memo, useActionState, useCallback, useDeferredValue, useMemo, useState, type ReactNode } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { stopBulk, tellStations } from "@/lib/bulk-actions";
import { Confirm } from "../confirm";
import { ErrorMessage, Hidden, Submit } from "../form-parts";
import { cardClass, inputClass } from "../styles";
import { State } from "./state";

type Props = { t: Dictionary; lang: Locale; organisation: string };

/** A station to choose. `about` is what else it is found by, such as its make. */
export type Choice = { id: string; name: string; about: string; state: "online" | "offline" | "wrong" };
export type SiteChoices = { id: string; name: string; stations: Choice[] };

export function ChooseStations({ t, lang, organisation, sites }: Props & { sites: SiteChoices[] }) {
  const [chosen, setChosen] = useState<ReadonlySet<string>>(new Set());
  const [search, setSearch] = useState("");
  const [state, setState] = useState("");
  const b = t.bulk;

  const wanted = useDeferredValue(search);
  const shown = useMemo(() => {
    const words = wanted.toLocaleLowerCase(lang).split(/\s+/).filter(Boolean);
    return sites
      .map((site) => ({
        ...site,
        stations: site.stations.filter((station) => {
          const text = `${site.name} ${station.name} ${station.about}`.toLocaleLowerCase(lang);
          return (!state || station.state === state) && words.every((word) => text.includes(word));
        }),
      }))
      .filter(({ stations }) => stations.length > 0);
  }, [sites, wanted, state, lang]);
  const all = shown.flatMap(({ stations }) => stations);

  const choose = useCallback((stations: Choice[], on: boolean) => {
    setChosen((before) => {
      const next = new Set(before);
      for (const { id } of stations) {
        if (on) next.add(id);
        else next.delete(id);
      }
      return next;
    });
  }, []);
  const count = String(chosen.size);
  const order = { t, lang, organisation, stations: [...chosen] };

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap gap-3">
        <input
          type="search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          aria-label={b.search}
          placeholder={b.search}
          className={`${inputClass} max-w-md flex-1 basis-64`}
        />
        <select value={state} onChange={(event) => setState(event.target.value)} aria-label={b.state} className={`${inputClass} w-auto`}>
          <option value="">{b.anyState}</option>
          <option value="online">{t.stations.online}</option>
          <option value="wrong">{t.stations.outOfOrder}</option>
          <option value="offline">{t.stations.offline}</option>
        </select>
      </div>
      {all.length > 0 ? (
        <>
          <Choose stations={all} chosen={chosen} choose={choose}>
            <span className="font-medium">{fill(b.all, { count: String(all.length) })}</span>
          </Choose>
          {shown.map((site) => (
            <ChooseAtSite key={site.id} t={t} site={site} chosen={chosen} choose={choose} />
          ))}
        </>
      ) : (
        <p className="text-muted">{b.nothing}</p>
      )}
      <div className={`${cardClass} sticky bottom-3 flex flex-wrap items-center justify-between gap-3 px-5 py-3 shadow-lg`}>
        <p role="status" className="font-medium tabular-nums">
          {fill(b.chosen, { count })}
        </p>
        <div className="flex flex-wrap gap-2">
          <Order {...order} order="restart" label={t.commands.restart} title={fill(b.restartTitle, { count })} text={b.restartText}>
            <label className="flex cursor-pointer items-start gap-3">
              <input type="checkbox" name="at_once" className="mt-1 accent-primary" />
              {t.commands.restartAtOnce}
            </label>
          </Order>
          <Order {...order} order="close" label={t.commands.close} title={fill(b.closeTitle, { count })} text={b.closeText} />
          <Order {...order} order="reopen" label={t.commands.reopen} title={fill(b.reopenTitle, { count })} text={b.reopenText} />
        </div>
      </div>
    </div>
  );
}

type Choosing = { chosen: ReadonlySet<string>; choose: (stations: Choice[], on: boolean) => void };

/** Drawn again only when something about this site changes: there can be thousands of stations. */
const ChooseAtSite = memo(
  function ChooseAtSite({ t, site, chosen, choose }: Choosing & { t: Dictionary; site: SiteChoices }) {
    return (
      <fieldset className={`${cardClass} [contain-intrinsic-size:auto_12rem] [content-visibility:auto]`}>
        <legend className="sr-only">{site.name}</legend>
        <Choose stations={site.stations} chosen={chosen} choose={choose} className="border-b border-line px-5 py-3">
          <span className="font-semibold tracking-tight wrap-anywhere">{site.name}</span>
        </Choose>
        <ul className="divide-y divide-line">
          {site.stations.map((station) => (
            <li key={station.id}>
              <Choose stations={[station]} chosen={chosen} choose={choose} className="px-5 py-3 hover:bg-hover">
                <span className="min-w-0 flex-1">
                  <span className="block wrap-anywhere">{station.name}</span>
                  {station.about && <span className="block text-sm text-muted wrap-anywhere">{station.about}</span>}
                </span>
                {station.state === "offline" && <State tone="off">{t.stations.offline}</State>}
                {station.state === "wrong" && <State tone="danger">{t.stations.outOfOrder}</State>}
              </Choose>
            </li>
          ))}
        </ul>
      </fieldset>
    );
  },
  (before, now) => before.site === now.site && now.site.stations.every(({ id }) => before.chosen.has(id) === now.chosen.has(id)),
);

/** A checkbox for one station or several, half checked if only some of them are chosen. */
function Choose({
  stations,
  chosen,
  choose,
  className = "",
  children,
}: Choosing & {
  stations: Choice[];
  className?: string;
  children: ReactNode;
}) {
  const count = stations.filter(({ id }) => chosen.has(id)).length;
  const every = count === stations.length;
  return (
    <label className={`flex cursor-pointer items-center gap-3 ${className}`}>
      <input
        type="checkbox"
        checked={every}
        ref={(box) => {
          if (box) box.indeterminate = count > 0 && !every;
        }}
        onChange={() => choose(stations, !every)}
        className="size-4 shrink-0 accent-primary"
      />
      {children}
    </label>
  );
}

function Order({
  t,
  lang,
  organisation,
  stations,
  order,
  label,
  title,
  text,
  children,
}: Props & { stations: string[]; order: "restart" | "close" | "reopen"; label: string; title: string; text: string; children?: ReactNode }) {
  const [state, action, pending] = useActionState(tellStations, {});
  return (
    <Confirm button={label} title={title} text={text} cancel={t.members.cancel} state={state} variant="secondary" disabled={stations.length === 0}>
      <form action={action} className="flex flex-wrap items-center justify-end gap-4">
        <Hidden lang={lang} organisation={organisation} order={order} stations={stations.join(" ")} />
        {children}
        <Submit pending={pending}>{label}</Submit>
      </form>
    </Confirm>
  );
}

export function StopBulkButton({ t, lang, organisation, bulk }: Props & { bulk: string }) {
  const [state, action, pending] = useActionState(stopBulk, {});
  return (
    <form action={action} className="flex flex-wrap items-center gap-2">
      <Hidden lang={lang} organisation={organisation} bulk={bulk} />
      <Submit pending={pending} variant="danger">
        {t.bulk.stop}
      </Submit>
      <ErrorMessage state={state} />
    </form>
  );
}
