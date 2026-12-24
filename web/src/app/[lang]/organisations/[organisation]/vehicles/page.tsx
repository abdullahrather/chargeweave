import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { may, organisationPath } from "@/lib/organisations";
import { listSites } from "@/lib/stations";
import { listVehicles } from "@/lib/vehicles";
import { Live } from "../../../live";
import { LocalTime } from "../../../local-time";
import { localeOf } from "../../../locale";
import { buttonClass, cardClass, linkClass } from "../../../styles";
import { Battery } from "../../station-parts";
import { VehicleForm } from "../../vehicle-forms";

type Props = PageProps<"/[lang]/organisations/[organisation]/vehicles">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).vehicles.title };
}

export default async function VehiclesPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const v = t.vehicles;
  const { organisation: id } = await params;
  const [vehicles, sites, operator] = await Promise.all([listVehicles(lang, id), listSites(lang, id), may(lang, id, "fleet.manage")]);
  const homes = sites.filter((site) => vehicles.some((vehicle) => vehicle.site_id === site.id));
  return (
    <div className={operator ? "grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]" : undefined}>
      <Live />
      <section className="flex min-w-0 flex-col gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="text-xl font-semibold tracking-tight">{v.title}</h1>
          <p className="text-muted">{v.intro}</p>
        </div>
        {homes.length > 0 && (
          <nav aria-label={t.departures.title} className="flex flex-wrap gap-2">
            {homes.map((site) => (
              <Link key={site.id} href={organisationPath(lang, id, `departures/${site.id}`)} className={buttonClass("secondary", "sm")}>
                {fill(t.departures.of, { name: site.name })}
              </Link>
            ))}
          </nav>
        )}
        {vehicles.length > 0 ? (
          <ul className="grid gap-3 sm:grid-cols-2">
            {vehicles.map((vehicle) => {
              const about = [vehicle.plate, vehicle.battery_kwh && fill(v.holds, { kwh: String(vehicle.battery_kwh) }), vehicle.site];
              return (
                <li key={vehicle.id} className={`${cardClass} flex items-center gap-4 p-4`}>
                  <Battery t={t} lang={lang} session={vehicle.charging} />
                  <div className="min-w-0">
                    <Link href={organisationPath(lang, id, `vehicles/${vehicle.id}`)} className="font-medium underline-offset-4 wrap-anywhere hover:underline">
                      {vehicle.name}
                    </Link>
                    <p className="text-sm text-muted wrap-anywhere empty:hidden">{about.filter(Boolean).join(" · ")}</p>
                    <p className="text-sm text-muted wrap-anywhere">
                      {vehicle.charging ? (
                        <>
                          {v.chargingAt}{" "}
                          <Link href={organisationPath(lang, id, `stations/${vehicle.charging.station_id}`)} className={linkClass}>
                            {vehicle.charging.station}
                          </Link>
                        </>
                      ) : (
                        v.away
                      )}
                    </p>
                    {vehicle.leaves_at && (
                      <p className="text-sm text-muted">
                        {t.timetable.leaves} <LocalTime lang={lang} at={vehicle.leaves_at} />
                      </p>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">
            {v.none} {operator && v.noneText}
          </p>
        )}
      </section>
      {operator && (
        <section className="flex flex-col gap-4">
          <h2 className="text-xl font-semibold tracking-tight">{v.add}</h2>
          <VehicleForm t={t} lang={lang} organisation={id} sites={sites.map(({ id, name }) => ({ id, name }))} />
        </section>
      )}
    </div>
  );
}
