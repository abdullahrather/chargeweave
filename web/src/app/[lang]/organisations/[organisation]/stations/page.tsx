import type { Metadata } from "next";
import Link from "next/link";
import { getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Station } from "@/lib/api/client";
import { organisationPath } from "@/lib/organisations";
import { countPoints, pointsOf, toneOf } from "@/lib/station-state";
import { listSites, listStations, mayOperate } from "@/lib/stations";
import { Live } from "../../../live";
import { LocalTime } from "../../../local-time";
import { localeOf } from "../../../locale";
import { buttonClass, cardClass } from "../../../styles";
import { Online, State, Views } from "../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).stations.title };
}

export default async function StationsPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  const [sites, stations, operator] = await Promise.all([listSites(lang, id), listStations(lang, id), mayOperate(lang, id)]);
  const page = (name: string) => organisationPath(lang, id, name);
  const addSite = (variant: "primary" | "secondary") => (
    <Link href={page("sites/new")} className={buttonClass(variant, "sm")}>
      {t.sites.add}
    </Link>
  );
  const counts = countPoints(stations);
  return (
    <div className="flex flex-col gap-8">
      <Live />
      <div className="flex flex-wrap items-center gap-4">
        <h1 className="text-xl font-semibold tracking-tight">{t.stations.title}</h1>
        {sites.length > 0 && <Views t={t} stations={page("stations")} current="list" />}
        {operator && sites.length > 0 && (
          <div className="ml-auto flex flex-wrap gap-2">
            {stations.length > 1 && (
              <Link href={page("stations/bulk")} className={buttonClass("secondary", "sm")}>
                {t.bulk.title}
              </Link>
            )}
            {addSite("secondary")}
          </div>
        )}
      </div>
      {sites.length === 0 && (
        <section className={`${cardClass} flex flex-col items-start gap-4 p-8`}>
          <div className="flex flex-col gap-1">
            <h2 className="text-lg font-semibold tracking-tight">{t.stations.none}</h2>
            <p className="text-muted">{operator ? t.stations.noneText : t.stations.noneViewer}</p>
          </div>
          {operator && addSite("primary")}
        </section>
      )}
      {stations.length > 0 && (
        <dl className={`${cardClass} grid grid-cols-2 gap-px overflow-hidden bg-line sm:grid-cols-4`}>
          <Count label={t.stations.free} value={counts.free} dot="bg-success" />
          <Count label={t.stations.charging} value={counts.charging} dot="bg-primary" />
          <Count label={t.stations.outOfOrder} value={counts.outOfOrder} dot="bg-danger" />
          <Count label={t.stations.offlineCount} value={counts.offline} dot="bg-muted" />
        </dl>
      )}
      {sites.map((site) => {
        const here = stations.filter((station) => station.site_id === site.id);
        return (
          <section key={site.id} id={`site-${site.id}`} className="flex scroll-mt-6 flex-col gap-3">
            <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
              <div className="min-w-0">
                <h2 className="text-lg font-semibold tracking-tight wrap-anywhere">{site.name}</h2>
                <p className="text-sm text-muted wrap-anywhere">{site.address}</p>
              </div>
              {operator && (
                <div className="flex flex-wrap gap-2">
                  <Link href={page(`sites/${site.id}`)} aria-label={`${t.sites.edit}: ${site.name}`} className={buttonClass("secondary", "sm")}>
                    {t.sites.edit}
                  </Link>
                  <Link
                    href={page(`sites/${site.id}/new-station`)}
                    aria-label={`${t.stations.add}: ${site.name}`}
                    className={buttonClass("secondary", "sm")}
                  >
                    {t.stations.add}
                  </Link>
                </div>
              )}
            </div>
            {here.length > 0 ? (
              <ul className={`${cardClass} divide-y divide-line overflow-hidden`}>
                {here.map((station) => (
                  <li key={station.id}>
                    <StationRow t={t} lang={lang} station={station} href={page(`stations/${station.id}`)} />
                  </li>
                ))}
              </ul>
            ) : (
              <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{t.stations.noStations}</p>
            )}
          </section>
        );
      })}
    </div>
  );
}

function Count({ label, value, dot }: { label: string; value: number; dot: string }) {
  return (
    <div className="flex flex-col-reverse justify-end bg-surface px-5 py-4">
      <dt className="flex items-center gap-2 text-sm text-muted">
        <span aria-hidden className={`size-2 shrink-0 rounded-full ${dot}`} />
        {label}
      </dt>
      <dd className="text-3xl font-semibold tracking-tight tabular-nums">{value}</dd>
    </div>
  );
}

function StationRow({ t, lang, station, href }: { t: Dictionary; lang: Locale; station: Station; href: string }) {
  const make = [station.vendor, station.model].filter(Boolean).join(" ");
  return (
    <Link href={href} className="flex flex-wrap items-center gap-x-6 gap-y-3 px-5 py-4 -outline-offset-2 transition-colors hover:bg-hover">
      <span className="min-w-0 flex-1 basis-56">
        <span className="block font-medium wrap-anywhere">{station.name}</span>
        <span className="block text-sm text-muted wrap-anywhere">{make || station.identity}</span>
      </span>
      <span className="flex flex-wrap items-center gap-2">
        {station.online && station.connectors.length > 0 ? (
          pointsOf(station).map(({ evse, status }) => (
            <State key={evse} tone={toneOf(status)}>
              <span className="tabular-nums text-muted">{evse}</span> {t.statuses[status]}
            </State>
          ))
        ) : (
          <>
            {!station.online && station.last_seen_at && (
              <span className="text-sm text-muted">
                {t.stations.lastSeen}: <LocalTime lang={lang} at={station.last_seen_at} />
              </span>
            )}
            <Online t={t} station={station} />
          </>
        )}
      </span>
    </Link>
  );
}
