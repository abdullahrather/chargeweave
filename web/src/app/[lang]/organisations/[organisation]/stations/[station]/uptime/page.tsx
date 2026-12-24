import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { may, organisationPath } from "@/lib/organisations";
import { todayInGermany } from "@/lib/price-days";
import { getStation } from "@/lib/stations";
import { spent, uptimePercent } from "@/lib/units";
import { getStationUptime, listDowntimes, listMaintenance } from "@/lib/uptime";
import { chosenMonth } from "@/lib/uptime-strip";
import { LocalTime } from "../../../../../local-time";
import { localeOf, queryValue } from "../../../../../locale";
import { buttonClass, cardClass } from "../../../../../styles";
import { Back } from "../../../../station-parts";
import { Downtimes, Legend, MaintenanceList, MonthChoice, Strip } from "../../../../uptime-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/[station]/uptime">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).uptime.title };
}

export default async function StationUptimePage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const u = t.uptime;
  const { organisation: id, station: stationId } = await params;
  const asked = await queryValue(searchParams, "month");
  await connection();
  const now = new Date();
  const month = chosenMonth(asked, todayInGermany(now));
  const [station, points, downtimes, everywhere, operator] = await Promise.all([
    getStation(lang, id, stationId),
    getStationUptime(lang, id, stationId, month),
    listDowntimes(lang, id, stationId, month),
    listMaintenance(lang, id, month),
    may(lang, id, "upkeep.manage"),
  ]);
  const planned = everywhere.filter((one) => one.site_id === station.site_id && (one.station_id === null || one.station_id === station.id));
  const heading = "text-lg font-semibold tracking-tight";
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, `stations/${station.id}`)}>{station.name}</Back>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h1 className="text-2xl font-semibold tracking-tight">{u.title}</h1>
          {operator && (
            <Link href={organisationPath(lang, id, `stations/uptime/plan?station=${station.id}`)} className={buttonClass("secondary", "sm")}>
              {u.plan}
            </Link>
          )}
        </div>
      </div>
      <MonthChoice t={t} lang={lang} path={organisationPath(lang, id, `stations/${station.id}/uptime`)} month={month} now={chosenMonth("", todayInGermany(now))} />
      {points.length === 0 ? (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{u.none}</p>
      ) : (
        <section aria-label={u.byPoint} className={`${cardClass} flex flex-col gap-6 p-5`}>
          {points.map((point) => (
            <div key={point.evse} className="flex flex-col gap-2">
              <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
                <h2 className="font-medium">{fill(t.stations.point, { number: String(point.evse) })}</h2>
                <p className="text-xl font-semibold tracking-tight tabular-nums">{uptimePercent(lang, point.percent)}</p>
              </div>
              <Strip month={month} evse={point.evse} since={point.since} now={now.getTime()} downtimes={downtimes} />
              <p className="text-sm text-muted">
                {fill(u.downFor, { down: spent(point.down_seconds) })}
                {point.maintenance_seconds > 0 && ` · ${fill(u.plannedFor, { planned: spent(point.maintenance_seconds) })}`}
                {" · "}
                {u.since} <LocalTime lang={lang} at={point.since} />
              </p>
            </div>
          ))}
          <Legend t={t} />
        </section>
      )}
      <section className="flex flex-col gap-3">
        <h2 className={heading}>{u.reported}</h2>
        <p className="max-w-2xl text-muted">{u.reportedText}</p>
        {downtimes.length > 0 ? <Downtimes t={t} lang={lang} downtimes={downtimes} /> : <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{u.noneReported}</p>}
      </section>
      {planned.length > 0 && (
        <section className="flex flex-col gap-3">
          <h2 className={heading}>{u.maintenance}</h2>
          <MaintenanceList t={t} lang={lang} organisation={id} planned={planned} now={now.getTime()} operator={operator} />
        </section>
      )}
    </div>
  );
}
