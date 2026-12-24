import type { Metadata } from "next";
import { renderSVG } from "uqr";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { guestAddress } from "@/lib/guests";
import { getOrganisation, organisationPath } from "@/lib/organisations";
import { getStation, listSites } from "@/lib/stations";
import { localeOf } from "../../../../../locale";
import { cardClass, linkClass } from "../../../../../styles";
import { Print } from "../../../../print";
import { Back } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/[station]/codes">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).guests.codes };
}

/** A sign for each charging point of a station, to print and stick on. */
export default async function CodesPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const g = t.guests;
  const { organisation: id, station: stationId } = await params;
  const [station, sites, { permissions }] = await Promise.all([getStation(lang, id, stationId), listSites(lang, id), getOrganisation(lang, id)]);
  const site = sites.find(({ id }) => id === station.site_id);
  // Technicians aren't told what guests reserve, so nothing is known here.
  const off = permissions.includes("business.see") && site?.guest_reserve === null;
  const points = [...new Set(station.connectors.map(({ evse }) => evse))];
  return (
    <section className="flex flex-col gap-6">
      <div className="flex flex-col gap-3 print:hidden">
        <Back href={organisationPath(lang, id, `stations/${station.id}`)}>{station.name}</Back>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-semibold tracking-tight">{g.codes}</h1>
          {points.length > 0 && <Print>{g.print}</Print>}
        </div>
        <p className="max-w-2xl text-muted">{g.codesText}</p>
        {site && off && <p className="max-w-2xl rounded-xl border border-dashed border-line px-5 py-4 text-muted">{fill(g.codesOff, { site: site.name })}</p>}
      </div>
      {points.length === 0 && <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{t.stations.noPoints}</p>}
      <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 print:block">
        {points.map((evse) => {
          const address = guestAddress(station.guest_code, evse);
          return (
            <li key={evse} className={`${cardClass} flex flex-col items-center gap-4 p-6 text-center print:mb-8 print:break-inside-avoid print:border-0 print:shadow-none`}>
              <h2 className="text-xl font-semibold tracking-tight">{g.scan}</h2>
              <div
                role="img"
                aria-label={fill(g.codeOf, { number: String(evse) })}
                className="w-full max-w-56 overflow-hidden rounded-lg bg-white p-2"
                // Made here from an address, so there is nothing foreign in it.
                dangerouslySetInnerHTML={{ __html: renderSVG(address, { ecc: "M", border: 2 }) }}
              />
              <p className="font-medium wrap-anywhere">
                {station.name} · {fill(t.stations.point, { number: String(evse) })}
              </p>
              <a href={address} className={`${linkClass} text-sm wrap-anywhere`}>
                {address.replace(/^https?:\/\//, "")}
              </a>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
