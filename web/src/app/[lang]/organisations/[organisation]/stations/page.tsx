import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Station } from "@/lib/api/client";
import { permissionsOf, organisationPath } from "@/lib/organisations";
import { sumCounts } from "@/lib/map";
import { atSite, sitePages } from "@/lib/site-pages";
import { pointsOf, toneOf } from "@/lib/station-state";
import { listSites, listStations } from "@/lib/stations";
import { Count } from "../../count";
import { Live } from "../../../live";
import { LocalTime } from "../../../local-time";
import { localeOf, queryValue } from "../../../locale";
import { buttonClass, cardClass } from "../../../styles";
import { Online, State, Views } from "../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).stations.title };
}

export default async function StationsPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  const [sites, may, wanted] = await Promise.all([listSites(lang, id), permissionsOf(lang, id), queryValue(searchParams, "site")]);
  const managing = may("network.manage");
  const pages = sitePages(sites);
  const current = Math.max(0, pages.findIndex((page) => page.some((site) => site.id === wanted)));
  const shown = pages[current] ?? [];
  const stations = shown.length > 0 ? await listStations(lang, id, shown.map((site) => site.id)) : [];
  const page = (name: string) => organisationPath(lang, id, name);
  const addSite = (variant: "primary" | "secondary") => (
    <Link href={page("sites/new")} className={buttonClass(variant, "sm")}>
      {t.sites.add}
    </Link>
  );
  const counts = sumCounts(sites.map(({ points }) => points));
  const total = sites.reduce((sum, site) => sum + site.stations, 0);
  const first = pages.slice(0, current).flat().length + 1;
  return (
    <div className="flex flex-col gap-8">
      <Live />
      <div className="flex flex-wrap items-center gap-4">
        <h1 className="text-xl font-semibold tracking-tight">{t.stations.title}</h1>
        {sites.length > 0 && <Views t={t} stations={page("stations")} current="list" />}
        {sites.length > 0 && (
          <div className="ml-auto flex flex-wrap gap-2">
            {total > 0 && (
              <Link href={page("stations/uptime")} className={buttonClass("secondary", "sm")}>
                {t.uptime.title}
              </Link>
            )}
            {may("firmware.manage") && total > 0 && (
              <Link href={page("stations/firmware")} className={buttonClass("secondary", "sm")}>
                {t.firmware.title}
              </Link>
            )}
            {managing && total > 0 && (
              <Link href={page("stations/settings")} className={buttonClass("secondary", "sm")}>
                {t.stationSettings.title}
              </Link>
            )}
            {managing && total > 0 && (
              <Link href={page("stations/plug-and-charge")} className={buttonClass("secondary", "sm")}>
                {t.plugAndCharge.title}
              </Link>
            )}
            {managing && total > 1 && (
              <Link href={page("stations/bulk")} className={buttonClass("secondary", "sm")}>
                {t.bulk.title}
              </Link>
            )}
            {managing && addSite("secondary")}
          </div>
        )}
      </div>
      {sites.length === 0 && (
        <section className={`${cardClass} flex flex-col items-start gap-4 p-8`}>
          <div className="flex flex-col gap-1">
            <h2 className="text-lg font-semibold tracking-tight">{t.stations.none}</h2>
            <p className="text-muted">{managing ? t.stations.noneText : t.stations.noneViewer}</p>
          </div>
          {managing && addSite("primary")}
        </section>
      )}
      {total > 0 && (
        <dl className={`${cardClass} grid grid-cols-2 gap-px overflow-hidden bg-line sm:grid-cols-4`}>
          <Count label={t.stations.free} value={counts.free} dot="bg-success" />
          <Count label={t.stations.charging} value={counts.charging} dot="bg-primary" />
          <Count label={t.stations.outOfOrder} value={counts.out_of_order} dot="bg-danger" />
          <Count label={t.stations.offlineCount} value={counts.offline} dot="bg-muted" />
        </dl>
      )}
      {shown.map((site) => {
        const here = stations.filter((station) => station.site_id === site.id);
        return (
          <section key={site.id} id={`site-${site.id}`} className="flex scroll-mt-6 flex-col gap-3">
            <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
              <div className="min-w-0">
                <h2 className="text-lg font-semibold tracking-tight wrap-anywhere">{site.name}</h2>
                <p className="text-sm text-muted wrap-anywhere">{site.address}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Link href={page(`sites/${site.id}/plan`)} aria-label={`${t.sitePlan.title}: ${site.name}`} className={buttonClass("secondary", "sm")}>
                  {t.sitePlan.title}
                </Link>
                <Link
                  href={page(`sites/${site.id}/circuits`)}
                  aria-label={`${t.circuits.title}: ${site.name}`}
                  className={buttonClass("secondary", "sm")}
                >
                  {t.circuits.title}
                </Link>
                {(managing || may("prices.manage") || may("billing.manage")) && (
                  <Link href={page(`sites/${site.id}`)} aria-label={`${t.sites.edit}: ${site.name}`} className={buttonClass("secondary", "sm")}>
                    {t.sites.edit}
                  </Link>
                )}
                {managing && (
                  <Link
                    href={page(`sites/${site.id}/new-station`)}
                    aria-label={`${t.stations.add}: ${site.name}`}
                    className={buttonClass("secondary", "sm")}
                  >
                    {t.stations.add}
                  </Link>
                )}
              </div>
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
      {pages.length > 1 && (
        <nav aria-label={t.stations.pages} className="flex flex-wrap items-center gap-3">
          {current > 0 && (
            <Link href={atSite(page("stations"), pages[current - 1][0].id)} className={buttonClass("secondary", "sm")}>
              {t.stations.previous}
            </Link>
          )}
          <span className="text-sm text-muted tabular-nums">
            {fill(t.stations.range, { first: String(first), last: String(first + shown.length - 1), count: String(sites.length) })}
          </span>
          {current < pages.length - 1 && (
            <Link href={atSite(page("stations"), pages[current + 1][0].id)} className={buttonClass("secondary", "sm")}>
              {t.stations.next}
            </Link>
          )}
        </nav>
      )}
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
