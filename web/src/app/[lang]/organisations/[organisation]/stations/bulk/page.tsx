import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fill, getDictionary } from "@/i18n/dictionaries";
import type { Station } from "@/lib/api/client";
import { listBulkCommands } from "@/lib/bulk";
import { describeOrder, progressOf } from "@/lib/bulk-progress";
import { organisationPath } from "@/lib/organisations";
import { countPoints } from "@/lib/station-state";
import { listSites, listStations, mayOperate } from "@/lib/stations";
import { Fresh } from "../../../../fresh";
import { LocalTime } from "../../../../local-time";
import { localeOf } from "../../../../locale";
import { cardClass, linkClass } from "../../../../styles";
import { ChooseStations, type Choice } from "../../../bulk-forms";
import { Back } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/bulk">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).bulk.title };
}

export default async function BulkPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  if (!(await mayOperate(lang, id))) notFound();
  const [sites, stations, before] = await Promise.all([listSites(lang, id), listStations(lang, id), listBulkCommands(lang, id)]);
  const choices = sites.map((site) => ({
    id: site.id,
    name: site.name,
    stations: stations
      .filter((station) => station.site_id === site.id)
      .map((station) => ({ id: station.id, name: station.name, about: aboutOf(station), state: stateOf(station) })),
  }));
  return (
    <div className="flex flex-col gap-8">
      <Back href={organisationPath(lang, id, "stations")}>{t.stations.title}</Back>
      <div className="flex max-w-prose flex-col gap-1">
        <h1 className="text-xl font-semibold tracking-tight">{t.bulk.title}</h1>
        <p className="text-muted">{t.bulk.intro}</p>
      </div>
      <Fresh>
        <ChooseStations t={t} lang={lang} organisation={id} sites={choices} />
      </Fresh>
      {before.length > 0 && (
        <section className="flex flex-col gap-3">
          <h2 className="text-lg font-semibold tracking-tight">{t.bulk.before}</h2>
          <ul className={`${cardClass} divide-y divide-line`}>
            {before.map((bulk) => (
              <li key={bulk.id} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 px-5 py-3.5">
                <Link href={organisationPath(lang, id, `stations/bulk/${bulk.id}`)} className={linkClass}>
                  {describeOrder(t, bulk.command)}
                </Link>
                <span className="text-sm text-muted">
                  {fill(t.bulk.done, progressOf(bulk.counts).words)} · {bulk.asked_by ?? t.history.someone} · <LocalTime lang={lang} at={bulk.created_at} />
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function aboutOf({ vendor, model, firmware_version, identity }: Station): string {
  return [vendor, model, firmware_version, identity].filter(Boolean).join(" · ");
}

function stateOf(station: Station): Choice["state"] {
  if (!station.online) return "offline";
  return countPoints([station]).outOfOrder > 0 || station.status === "faulted" ? "wrong" : "online";
}
