"use client";

import Link from "next/link";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Counts } from "@/lib/api/client";
import { groupPlaces, sumCounts, type Group, type Place } from "@/lib/map";
import { atSite } from "@/lib/site-pages";
import { cardClass, linkClass } from "../styles";
import { BaseMap, boundsOf, Marker, type Shown } from "./base-map";

type Look = { key: keyof Counts; dot: string; ring: string };
const LOOKS: Look[] = [
  { key: "free", dot: "bg-success", ring: "stroke-success" },
  { key: "charging", dot: "bg-primary", ring: "stroke-primary" },
  { key: "busy", dot: "bg-foreground", ring: "stroke-foreground" },
  { key: "out_of_order", dot: "bg-danger", ring: "stroke-danger" },
  { key: "offline", dot: "bg-muted", ring: "stroke-muted" },
];
const CLOSEST = 18;
// Milliseconds. Left to itself, the map takes longer the further it goes.
export const FLIGHT = 1200;

/** The sites on a map, and the same as a list beside it. */
export function SiteMap({ t, places, stations, children }: { t: Dictionary; places: Place[]; stations: string; children?: ReactNode }) {
  const [selected, setSelected] = useState<string[]>([]);
  const [shown, setShown] = useState<Shown>();
  const chosen = places.filter(({ id }) => selected.includes(id));

  const go = (place: Place) => {
    setSelected([place.id]);
    const { latitude, longitude } = place.position;
    shown?.map.flyTo({ center: [longitude, latitude], zoom: Math.max(shown.map.getZoom(), 14), duration: FLIGHT });
  };

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <div className={`${cardClass} relative overflow-hidden`}>
        <BaseMap t={t} start={places.map(({ position }) => position)} className="h-[26rem] lg:h-[36rem]">
          {(now) => <Groups t={t} shown={now} ready={setShown} places={places} selected={selected} select={setSelected} />}
        </BaseMap>
        {chosen.length > 0 && (
          <ChosenPlaces t={t} places={chosen} close={() => setSelected([])}>
            {(place) => (
              <>
                <About t={t} place={place} />
                <Link href={atSite(stations, place.id)} aria-label={`${t.map.here}: ${place.name}`} className={`${linkClass} text-sm`}>
                  {t.map.here}
                </Link>
              </>
            )}
          </ChosenPlaces>
        )}
      </div>
      <div className="flex flex-col gap-6">
        {places.length > 0 && (
          <section className="flex flex-col gap-3">
            <h2 className="font-semibold tracking-tight">{t.map.sites}</h2>
            <ul className={`${cardClass} max-h-[36rem] divide-y divide-line overflow-y-auto`}>
              {places.map((place) => (
                <li key={place.id}>
                  <button
                    type="button"
                    onClick={() => go(place)}
                    aria-pressed={selected.includes(place.id)}
                    className="flex w-full flex-col gap-2 px-4 py-3 text-left -outline-offset-2 transition-colors hover:bg-hover aria-pressed:bg-hover"
                  >
                    <About t={t} place={place} />
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
        {children}
      </div>
    </div>
  );
}

/** About the sites behind a marker, in a corner of the map. */
export function ChosenPlaces<T extends { id: string; name: string }>({
  t,
  places,
  close,
  children,
}: {
  t: Dictionary;
  places: T[];
  close: () => void;
  children: (place: T) => ReactNode;
}) {
  return (
    <section
      aria-label={places.length === 1 ? places[0].name : fill(t.map.group, { count: String(places.length) })}
      className="absolute inset-x-3 bottom-9 max-h-60 animate-enter overflow-y-auto rounded-xl border border-line bg-surface shadow-lg sm:right-auto sm:w-80"
    >
      <button
        type="button"
        onClick={close}
        aria-label={t.map.close}
        className="absolute top-2 right-2 grid size-8 place-items-center rounded-lg text-muted hover:bg-hover hover:text-foreground"
      >
        <svg aria-hidden viewBox="0 0 20 20" className="size-4" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
          <path d="m5 5 10 10M15 5 5 15" />
        </svg>
      </button>
      <ul className="divide-y divide-line">
        {places.map((place) => (
          <li key={place.id} className="flex flex-col items-start gap-2 p-4 pr-12">
            {children(place)}
          </li>
        ))}
      </ul>
    </section>
  );
}

function About({ t, place }: { t: Dictionary; place: Place }) {
  const labels: Record<keyof Counts, string> = {
    free: t.stations.free,
    charging: t.stations.charging,
    busy: t.statuses.occupied,
    out_of_order: t.stations.outOfOrder,
    offline: t.stations.offlineCount,
  };
  const looks = LOOKS.filter(({ key }) => place.counts[key] > 0);
  return (
    <>
      <span className="block">
        <span className="block font-medium wrap-anywhere">{place.name}</span>
        <span className="block text-sm text-muted wrap-anywhere">{place.address}</span>
      </span>
      <span className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
        {looks.map(({ key, dot }) => (
          <span key={key} className="flex items-center gap-1.5">
            <span aria-hidden className={`size-2 rounded-full ${dot}`} />
            <span className="tabular-nums">{place.counts[key]}</span> {labels[key]}
          </span>
        ))}
        {looks.length === 0 && <span className="text-muted">{t.stations.noStations}</span>}
      </span>
    </>
  );
}

export function Groups({
  t,
  shown,
  ready,
  places,
  selected,
  select,
}: {
  t: Dictionary;
  shown: Shown;
  ready: (shown: Shown | undefined) => void;
  places: Place[];
  selected: string[];
  select: (ids: string[]) => void;
}) {
  const { gl, map } = shown;
  const [view, setView] = useState(() => ({ zoom: map.getZoom(), bounds: map.getBounds() }));
  useEffect(() => {
    ready(shown);
    const { unsubscribe } = map.on("moveend", () => setView({ zoom: map.getZoom(), bounds: map.getBounds() }));
    return () => {
      unsubscribe();
      ready(undefined);
    };
  }, [shown, map, ready]);

  const groups = useMemo(() => groupPlaces(places, view.zoom), [places, view.zoom]);
  const inSight = groups.filter(({ position }) => view.bounds.contains([position.longitude, position.latitude]));

  const open = ({ places }: Group<Place>) => {
    // Sites at the same address stay together however close one looks.
    if (places.length === 1 || groupPlaces(places, CLOSEST).length === 1) return select(places.map(({ id }) => id));
    map.fitBounds(gl.LngLatBounds.convert(boundsOf(places.map(({ position }) => position))), { padding: 96, maxZoom: CLOSEST, duration: FLIGHT });
  };

  return inSight.map((group) => {
    const [place] = group.places;
    const name = group.places.length === 1 ? place.name : fill(t.map.group, { count: String(group.places.length) });
    return (
      <Marker key={place.id} shown={shown} position={group.position} anchor="center">
        {/* The list beside the map is the way there for the keyboard. */}
        <button
          type="button"
          tabIndex={-1}
          aria-label={name}
          data-selected={group.places.some(({ id }) => selected.includes(id)) || undefined}
          onClick={(event) => {
            event.stopPropagation();
            open(group);
          }}
          className="group relative grid size-11 cursor-pointer place-items-center rounded-full bg-surface shadow-md transition-[scale] duration-150 hover:scale-110 data-selected:scale-110"
        >
          <Ring counts={sumCounts(group.places.map(({ counts }) => counts))} />
          {group.places.length > 1 ? (
            <span className="text-sm font-semibold tabular-nums">{group.places.length}</span>
          ) : (
            <>
              <svg aria-hidden viewBox="0 0 20 20" className="size-4 fill-foreground">
                <path d="M11.5 1.5 4 11.5h5l-1 7 7.5-10h-5z" />
              </svg>
              <span className="absolute top-full mt-1 max-w-32 truncate rounded-md bg-surface px-1.5 py-0.5 text-xs font-medium shadow-xs group-data-selected:max-w-none">
                {name}
              </span>
            </>
          )}
        </button>
      </Marker>
    );
  });
}

/** What the charging points do, as shares of a circle. */
function Ring({ counts }: { counts: Counts }) {
  const all = LOOKS.reduce((sum, { key }) => sum + counts[key], 0);
  const parts = LOOKS.filter(({ key }) => counts[key] > 0);
  // How many points come before each part.
  const before = parts.map((_, i) => parts.slice(0, i).reduce((sum, { key }) => sum + counts[key], 0));
  const gap = parts.length > 1 ? 3 : 0;
  return (
    <svg aria-hidden viewBox="0 0 44 44" className="absolute inset-0 -rotate-90" fill="none" strokeWidth="4">
      {all === 0 && <circle cx="22" cy="22" r="19" className="stroke-line" />}
      {parts.map(({ key, ring }, i) => (
        <circle
          key={key}
          cx="22"
          cy="22"
          r="19"
          pathLength="100"
          strokeDasharray={`${Math.max(1, (counts[key] / all) * 100 - gap)} 100`}
          strokeDashoffset={(-before[i] / all) * 100}
          className={ring}
        />
      ))}
    </svg>
  );
}
