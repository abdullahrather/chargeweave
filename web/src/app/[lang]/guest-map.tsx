"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { GuestSite, GuestSites, Plug } from "@/lib/api/client";
import { fits, PLUGS, POWERS, sectionOf } from "@/lib/guest-map";
import type { Place } from "@/lib/map";
import { kilowatts } from "@/lib/units";
import { Choice } from "./form-parts";
import { BaseMap, type Shown } from "./organisations/base-map";
import { ChosenPlaces, FLIGHT, Groups } from "./organisations/site-map";
import { buttonClass, cardClass, linkClass } from "./styles";

// Milliseconds.
const READ_AGAIN = 30_000;

/** Where guests can pay, on a map and as a list. Reads what is in view, and again whenever that changes. */
export function GuestMap({ t, lang }: { t: Dictionary; lang: Locale }) {
  const m = t.publicMap;
  const [shown, setShown] = useState<Shown>();
  const [found, setFound] = useState<GuestSites>();
  const [failed, setFailed] = useState(false);
  const [plug, setPlug] = useState<Plug | "">("");
  const [least, setLeast] = useState(0);
  const [selected, setSelected] = useState<string[]>([]);
  const [locating, setLocating] = useState<"asking" | "unknown">();

  useEffect(() => {
    if (!shown) return;
    const { map } = shown;
    let asked: AbortController | undefined;
    const read = async () => {
      asked?.abort();
      const { signal } = (asked = new AbortController());
      const bounds = map.getBounds();
      const edges = sectionOf({ south: bounds.getSouth(), west: bounds.getWest(), north: bounds.getNorth(), east: bounds.getEast() });
      const query = new URLSearchParams(Object.entries(edges).map(([edge, degrees]) => [edge, String(degrees)]));
      try {
        const response = await fetch(`/${lang}/map/sites?${query}`, { signal });
        if (!response.ok) throw new Error(`The website answered ${response.status}`);
        const sites = (await response.json()) as GuestSites;
        if (signal.aborted) return;
        setFound(sites);
        setFailed(false);
      } catch (error) {
        if (signal.aborted) return;
        console.error("The sites can't be loaded", error);
        setFailed(true);
      }
    };
    void read();
    const { unsubscribe } = map.on("moveend", () => void read());
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") void read();
    }, READ_AGAIN);
    return () => {
      asked?.abort();
      unsubscribe();
      clearInterval(timer);
    };
  }, [shown, lang]);

  const sites = useMemo(() => found?.sites.filter((site) => fits(site, { plug, kilowatts: least })) ?? [], [found, plug, least]);
  const places = useMemo(() => sites.map(placeOf), [sites]);
  const chosen = sites.filter(({ id }) => selected.includes(id));
  const close = useCallback(() => setSelected([]), []);

  const goToMe = () => {
    setLocating("asking");
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setLocating(undefined);
        shown?.map.flyTo({ center: [coords.longitude, coords.latitude], zoom: 12, duration: FLIGHT });
      },
      () => setLocating("unknown"),
      { timeout: 10_000, maximumAge: 60_000 },
    );
  };

  return (
    <div className="flex flex-col gap-4">
      <div className="grid grid-cols-2 items-end gap-3 sm:flex sm:flex-wrap">
        <Choice name="plug" label={m.plug} value={plug} onChange={(event) => setPlug(event.target.value as Plug | "")}>
          <option value="">{m.anyPlug}</option>
          {PLUGS.map((plug) => (
            <option key={plug} value={plug}>
              {m.plugs[plug]}
            </option>
          ))}
        </Choice>
        <Choice name="power" label={m.power} value={least} onChange={(event) => setLeast(Number(event.target.value))}>
          <option value={0}>{m.anyPower}</option>
          {POWERS.map((power) => (
            <option key={power} value={power}>
              {fill(m.atLeast, { power: kilowatts(lang, power) })}
            </option>
          ))}
        </Choice>
        <button type="button" onClick={goToMe} disabled={!shown || locating === "asking"} className={`${buttonClass("secondary")} max-sm:col-span-2`}>
          {m.near}
        </button>
        <p role="status" className="text-sm text-muted empty:hidden max-sm:col-span-2 sm:pb-3">
          {locating === "unknown" && m.unknown}
        </p>
      </div>
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className={`${cardClass} relative overflow-hidden`}>
          <BaseMap t={t} start={[]} inAddress className="h-[26rem] lg:h-[36rem]">
            {(now) => <Groups t={t} shown={now} ready={setShown} places={places} selected={selected} select={setSelected} />}
          </BaseMap>
          {chosen.length > 0 && (
            <ChosenPlaces t={t} places={chosen} close={close}>
              {(site) => (
                <>
                  <About t={t} lang={lang} site={site} />
                  <Link href={`/${lang}/map/${site.id}`} aria-label={`${m.open}: ${site.name}`} className={`${linkClass} text-sm`}>
                    {m.open}
                  </Link>
                </>
              )}
            </ChosenPlaces>
          )}
        </div>
        <section aria-labelledby="in-view" className="flex flex-col gap-3">
          <h2 id="in-view" className="font-semibold tracking-tight">
            {m.inView}
          </h2>
          {sites.length > 0 && (
            <ul className={`${cardClass} max-h-[34rem] divide-y divide-line overflow-y-auto`}>
              {sites.map((site) => (
                <li key={site.id}>
                  <Link href={`/${lang}/map/${site.id}`} className="flex flex-col gap-1.5 px-4 py-3 -outline-offset-2 transition-colors hover:bg-hover">
                    <About t={t} lang={lang} site={site} />
                  </Link>
                </li>
              ))}
            </ul>
          )}
          <p role="status" className="text-sm text-muted empty:hidden">
            {failed ? m.failed : found && sites.length === 0 ? m.nothing : found?.more ? m.more : ""}
          </p>
        </section>
      </div>
    </div>
  );
}

function placeOf({ id, name, address, position, points, free }: GuestSite): Place {
  return { id, name, address, position, counts: { free, charging: points - free, busy: 0, out_of_order: 0, offline: 0 } };
}

function About({ t, lang, site }: { t: Dictionary; lang: Locale; site: GuestSite }) {
  const m = t.publicMap;
  const facts = [...site.plugs.map((plug) => m.plugs[plug]), ...(site.kilowatts === null ? [] : [fill(m.upTo, { power: kilowatts(lang, site.kilowatts) })])];
  return (
    <>
      <span className="block">
        <span className="block font-medium wrap-anywhere">{site.name}</span>
        <span className="block text-sm text-muted wrap-anywhere">{site.address}</span>
      </span>
      <span className="flex items-center gap-1.5 text-sm">
        <span aria-hidden className={`size-2 rounded-full ${site.free > 0 ? "bg-success" : "bg-muted"}`} />
        <span className="tabular-nums">{fill(m.free, { free: String(site.free), points: String(site.points) })}</span>
      </span>
      {facts.length > 0 && <span className="text-sm text-muted">{facts.join(" · ")}</span>}
    </>
  );
}
