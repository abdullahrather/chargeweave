import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { may, organisationPath } from "@/lib/organisations";
import { listSites, listStations } from "@/lib/stations";
import { localeOf, queryValue } from "../../../../../locale";
import { PlanMaintenanceForm } from "../../../../maintenance-forms";
import { Back } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/uptime/plan">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).uptime.plan };
}

export default async function PlanMaintenancePage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  const station = await queryValue(searchParams, "station");
  const [operator, sites, stations] = await Promise.all([may(lang, id, "upkeep.manage"), listSites(lang, id), listStations(lang, id)]);
  if (!operator) notFound();
  const places = sites.flatMap((site) => [
    { value: `site:${site.id}`, name: fill(t.tickets.wholeSite, { site: site.name }) },
    ...stations.filter((one) => one.site_id === site.id).map((one) => ({ value: `station:${one.id}`, name: `${one.name}, ${site.name}` })),
  ]);
  const back = organisationPath(lang, id, "stations/uptime");
  return (
    <div className="flex max-w-2xl flex-col gap-6">
      <div className="flex flex-col gap-3">
        <Back href={back}>{t.uptime.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{t.uptime.plan}</h1>
        <p className="text-muted">{t.uptime.maintenanceText}</p>
      </div>
      {places.length > 0 ? (
        <PlanMaintenanceForm t={t} lang={lang} organisation={id} places={places} place={station ? `station:${station}` : undefined} back={back} />
      ) : (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{t.stations.none}</p>
      )}
    </div>
  );
}
