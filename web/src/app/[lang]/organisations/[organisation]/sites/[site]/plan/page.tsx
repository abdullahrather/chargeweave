import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { ChargingSession, Reservation, Station } from "@/lib/api/client";
import { may, organisationPath } from "@/lib/organisations";
import { sizeOf } from "@/lib/site-plan";
import { pointsOf, toneOf } from "@/lib/station-state";
import { getSite, listOngoing, listReservations, listStations } from "@/lib/stations";
import { percent } from "@/lib/units";
import { Fresh } from "../../../../../fresh";
import { Live } from "../../../../../live";
import { localeOf, queryValue } from "../../../../../locale";
import { buttonClass, cardClass } from "../../../../../styles";
import { PlanEditor } from "../../../../plan-editor";
import { squares } from "../../../../plan-squares";
import { dots } from "../../../../state";
import { Back } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/sites/[site]/plan">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const lang = await localeOf(params);
  const { organisation, site } = await params;
  return { title: fill(getDictionary(lang).sitePlan.of, { name: (await getSite(lang, organisation, site)).name }) };
}

export default async function SitePlanPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const p = t.sitePlan;
  const { organisation: id, site: siteId } = await params;
  const [site, stations, operator, change] = await Promise.all([
    getSite(lang, id, siteId),
    listStations(lang, id, [siteId]),
    may(lang, id, "network.manage"),
    queryValue(searchParams, "change"),
  ]);
  const path = organisationPath(lang, id, `sites/${site.id}/plan`);
  const changing = Boolean(change) && operator && stations.length > 0;
  const placed = stations.flatMap((station) => (station.spot ? [{ station, spot: station.spot }] : []));
  const missing = stations.filter(({ spot }) => !spot);
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "stations")}>{t.stations.title}</Back>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{fill(p.of, { name: site.name })}</h1>
          {operator && !changing && stations.length > 0 && (
            <Link href={`${path}?change=yes`} className={buttonClass(placed.length > 0 ? "secondary" : "primary", "sm")}>
              {p.arrange}
            </Link>
          )}
        </div>
        {!changing && placed.length > 0 && <p className="text-muted">{p.intro}</p>}
      </div>
      {changing ? (
        <Fresh>
          <PlanEditor t={t} lang={lang} organisation={id} site={site.id} stations={stations.map(({ id, name, spot }) => ({ id, name, spot }))} back={path} />
        </Fresh>
      ) : (
        <Shown {...{ t, lang, placed, missing }} organisation={id} site={site.id} />
      )}
    </div>
  );
}

type Placed = { station: Station; spot: { column: number; row: number } };

async function Shown({ t, lang, organisation, site, placed, missing }: { t: Dictionary; lang: Locale; organisation: string; site: string; placed: Placed[]; missing: Station[] }) {
  const p = t.sitePlan;
  const [sessions, reservations] = await Promise.all([listOngoing(lang, organisation, site), listReservations(lang, organisation, { site_id: site })]);
  const tile = (station: Station) => (
    <Tile
      {...{ t, lang, station }}
      href={organisationPath(lang, organisation, `stations/${station.id}`)}
      sessions={sessions.filter(({ station_id }) => station_id === station.id)}
      reservations={reservations.filter(({ station_id }) => station_id === station.id)}
    />
  );
  // As people read.
  const inOrder = placed.toSorted((one, other) => one.spot.row - other.spot.row || one.spot.column - other.spot.column);
  return (
    <>
      <Live />
      {placed.length > 0 ? (
        <div className={`${cardClass} overflow-auto bg-background p-4`} tabIndex={0} role="region" aria-label={p.title}>
          <ul className={squares.board} style={squares.size(sizeOf(Object.fromEntries(placed.map(({ station, spot }) => [station.id, spot]))))}>
            {inOrder.map(({ station, spot }) => (
              <li key={station.id} style={squares.at(spot)}>
                {tile(station)}
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{missing.length > 0 ? p.none : p.noStations}</p>
      )}
      {missing.length > 0 && (
        <section className="flex flex-col gap-3">
          <h2 className="font-semibold tracking-tight">{p.tray}</h2>
          <ul className="flex flex-wrap gap-2">
            {missing.map((station) => (
              <li key={station.id} className="w-38">
                {tile(station)}
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

function Tile({ t, lang, station, href, sessions, reservations }: { t: Dictionary; lang: Locale; station: Station; href: string; sessions: ChargingSession[]; reservations: Reservation[] }) {
  const points = station.online ? pointsOf(station, sessions) : [];
  return (
    <Link
      href={href}
      className="flex h-full flex-col gap-2 rounded-lg border border-line bg-surface px-3 py-2 text-sm shadow-xs transition-colors hover:border-foreground"
    >
      <span className="font-medium wrap-anywhere">{station.name}</span>
      {points.map(({ evse, status, session }) => {
        const level = session?.soc ?? null;
        const kept = reservations.find((one) => one.evse === evse);
        const whose = session?.vehicle ?? kept?.vehicle ?? kept?.card;
        return (
          <span key={evse} className="flex flex-col gap-1">
            <span className="flex items-start gap-1.5">
              <span aria-hidden className={`mt-1.5 size-2 shrink-0 rounded-full ${dots[toneOf(status)]}`} />
              <span className="min-w-0 flex-1 wrap-anywhere">
                {t.statuses[status]}
                {whose && <span className="block text-muted">{whose}</span>}
              </span>
              {level !== null && <span className="tabular-nums">{percent(lang, level)}</span>}
            </span>
            {level !== null && (
              <span aria-hidden className="h-1 overflow-hidden rounded-full bg-line">
                <span className="block h-full rounded-full bg-primary transition-[width] duration-700" style={{ width: `${Math.min(100, Math.max(0, level))}%` }} />
              </span>
            )}
          </span>
        );
      })}
      {points.length === 0 && (
        <span className="flex items-center gap-1.5 text-muted">
          <span aria-hidden className={`size-2 shrink-0 rounded-full ${dots[station.online ? "free" : "off"]}`} />
          {station.online ? t.stations.online : station.last_seen_at ? t.stations.offline : t.stations.never}
        </span>
      )}
    </Link>
  );
}
