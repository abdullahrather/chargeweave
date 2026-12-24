import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { organisationPath } from "@/lib/organisations";
import { todayInGermany } from "@/lib/price-days";
import { mayOperate } from "@/lib/stations";
import { getUptime, listMaintenance } from "@/lib/uptime";
import { chosenMonth } from "@/lib/uptime-strip";
import { localeOf, queryValue } from "../../../../locale";
import { buttonClass, linkClass } from "../../../../styles";
import { Back } from "../../../station-parts";
import { Figures, MaintenanceList, MonthChoice, UptimeTable } from "../../../uptime-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/uptime">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).uptime.title };
}

export default async function UptimePage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const u = t.uptime;
  const { organisation: id } = await params;
  const asked = await queryValue(searchParams, "month");
  await connection();
  const now = new Date();
  const month = chosenMonth(asked, todayInGermany(now));
  const [uptime, planned, operator] = await Promise.all([getUptime(lang, id, month), listMaintenance(lang, id), mayOperate(lang, id)]);
  const path = organisationPath(lang, id, "stations/uptime");
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "stations")}>{t.stations.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{u.title}</h1>
        <p className="max-w-2xl text-muted">{u.intro}</p>
      </div>
      <MonthChoice t={t} lang={lang} path={path} month={month} now={chosenMonth("", todayInGermany(now))} />
      {uptime.points === 0 ? (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{u.none}</p>
      ) : (
        <>
          <Figures t={t} lang={lang} uptime={uptime} />
          <UptimeTable
            t={t}
            lang={lang}
            label={u.bySite}
            rows={uptime.sites.map((site) => ({
              ...site,
              key: site.site_id,
              name: site.site,
              href: `${path}/${site.site_id}?month=${month}`,
              detail: fill(site.points === 1 ? u.onePoint : u.points, { count: String(site.points) }),
            }))}
          />
          <div className="flex flex-wrap gap-x-6 gap-y-2">
            <a href={`${path}/export?month=${month}`} download className={linkClass}>
              {u.export}
            </a>
            <a href={`${path}/export?month=${month}&lines=downtimes`} download className={linkClass}>
              {u.exportDowntimes}
            </a>
          </div>
        </>
      )}
      <section className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h2 className="text-lg font-semibold tracking-tight">{u.maintenance}</h2>
          {operator && (
            <Link href={`${path}/plan`} className={buttonClass("secondary", "sm")}>
              {u.plan}
            </Link>
          )}
        </div>
        <p className="max-w-2xl text-muted">{u.maintenanceText}</p>
        {planned.length > 0 ? (
          <MaintenanceList t={t} lang={lang} organisation={id} planned={planned} now={now.getTime()} operator={operator} />
        ) : (
          <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{u.nonePlanned}</p>
        )}
      </section>
    </div>
  );
}
