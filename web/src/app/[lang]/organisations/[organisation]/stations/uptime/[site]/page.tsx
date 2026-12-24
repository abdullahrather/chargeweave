import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { connection } from "next/server";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { organisationPath } from "@/lib/organisations";
import { todayInGermany } from "@/lib/price-days";
import { listSites } from "@/lib/stations";
import { getSiteUptime } from "@/lib/uptime";
import { chosenMonth } from "@/lib/uptime-strip";
import { localeOf, queryValue } from "../../../../../locale";
import { Back } from "../../../../station-parts";
import { MonthChoice, UptimeTable } from "../../../../uptime-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/uptime/[site]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).uptime.title };
}

export default async function SiteUptimePage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const u = t.uptime;
  const { organisation: id, site: siteId } = await params;
  const asked = await queryValue(searchParams, "month");
  await connection();
  const today = todayInGermany(new Date());
  const month = chosenMonth(asked, today);
  const [points, sites] = await Promise.all([getSiteUptime(lang, id, siteId, month), listSites(lang, id)]);
  const site = sites.find((one) => one.id === siteId);
  if (!site) notFound();
  const path = organisationPath(lang, id, "stations/uptime");
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-3">
        <Back href={`${path}?month=${month}`}>{u.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{site.name}</h1>
        <p className="text-muted wrap-anywhere">{site.address}</p>
      </div>
      <MonthChoice t={t} lang={lang} path={`${path}/${siteId}`} month={month} now={chosenMonth("", today)} />
      {points.length === 0 ? (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{u.none}</p>
      ) : (
        <UptimeTable
          t={t}
          lang={lang}
          label={u.byPoint}
          rows={points.map((point) => ({
            ...point,
            key: `${point.station_id} ${point.evse}`,
            name: point.station,
            href: organisationPath(lang, id, `stations/${point.station_id}/uptime?month=${month}`),
            detail: fill(t.stations.point, { number: String(point.evse) }),
          }))}
        />
      )}
    </div>
  );
}
