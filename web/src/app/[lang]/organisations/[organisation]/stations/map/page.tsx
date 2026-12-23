import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary } from "@/i18n/dictionaries";
import type { Station } from "@/lib/api/client";
import type { Place } from "@/lib/map";
import { organisationPath } from "@/lib/organisations";
import { countPoints } from "@/lib/station-state";
import { listSites, listStations, mayOperate } from "@/lib/stations";
import { Live } from "../../../../live";
import { localeOf } from "../../../../locale";
import { cardClass, linkClass } from "../../../../styles";
import { SiteMap } from "../../../site-map";
import { Views } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/map">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).map.title };
}

export default async function MapPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  const [sites, stations, operator] = await Promise.all([listSites(lang, id), listStations(lang, id), mayOperate(lang, id)]);
  const page = (name: string) => organisationPath(lang, id, name);

  const at = new Map<string, Station[]>(sites.map((site) => [site.id, []]));
  for (const station of stations) at.get(station.site_id)?.push(station);
  const places: Place[] = sites.flatMap(({ id, name, address, position }) =>
    position ? { id, name, address, position, counts: countPoints(at.get(id) ?? []) } : [],
  );
  const missing = sites.filter(({ position }) => !position);

  return (
    <div className="flex flex-col gap-8">
      <Live />
      <div className="flex flex-wrap items-center gap-4">
        <h1 className="text-xl font-semibold tracking-tight">{t.map.title}</h1>
        <Views t={t} stations={page("stations")} current="map" />
      </div>
      <SiteMap t={t} places={places} stations={page("stations")}>
        {missing.length > 0 && (
          <section className="flex flex-col gap-3">
            <h2 className="font-semibold tracking-tight">{t.map.missing}</h2>
            <ul className={`${cardClass} divide-y divide-line`}>
              {missing.map((site) => (
                <li key={site.id} className="px-4 py-3 wrap-anywhere">
                  {operator ? (
                    <Link href={page(`sites/${site.id}`)} aria-label={fill(t.map.place, { name: site.name })} className={linkClass}>
                      {site.name}
                    </Link>
                  ) : (
                    site.name
                  )}
                </li>
              ))}
            </ul>
          </section>
        )}
      </SiteMap>
    </div>
  );
}
