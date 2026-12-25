import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { may, organisationPath } from "@/lib/organisations";
import { listReservations, listSessions, listSites } from "@/lib/stations";
import { percent } from "@/lib/units";
import { getVehicle } from "@/lib/vehicles";
import { Fresh } from "../../../../fresh";
import { Live } from "../../../../live";
import { LocalTime } from "../../../../local-time";
import { localeOf, queryValue } from "../../../../locale";
import { buttonClass, cardClass, linkClass } from "../../../../styles";
import { Back, Battery, Rows, Sessions } from "../../../station-parts";
import { TimetableForm, Week } from "../../../timetable";
import { DeleteVehicleButton, VehicleForm } from "../../../vehicle-forms";

type Props = PageProps<"/[lang]/organisations/[organisation]/vehicles/[vehicle]">;

const PAGE = 20;
const heading = "text-lg font-semibold tracking-tight";

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { organisation, vehicle } = await params;
  return { title: (await getVehicle(await localeOf(params), organisation, vehicle)).name };
}

export default async function VehiclePage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const v = t.vehicles;
  const w = t.timetable;
  const { organisation: id, vehicle: vehicleId } = await params;
  const before = await queryValue(searchParams, "before");
  const vehicle = await getVehicle(lang, id, vehicleId);
  const [sessions, sites, operator, reservations] = await Promise.all([
    listSessions(lang, id, { vehicle_id: vehicle.id, before: before || undefined, limit: PAGE }),
    listSites(lang, id),
    may(lang, id, "fleet.manage"),
    listReservations(lang, id, { vehicle_id: vehicle.id }),
  ]);
  const path = organisationPath(lang, id, `vehicles/${vehicle.id}`);
  const cards = organisationPath(lang, id, "cards");
  return (
    <div className="flex flex-col gap-8">
      <Live />
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "vehicles")}>{v.title}</Back>
        <div className="flex items-center gap-4">
          <Battery t={t} lang={lang} session={vehicle.charging} />
          <div className="min-w-0">
            <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{vehicle.name}</h1>
            <p className="text-muted wrap-anywhere">
              {vehicle.charging ? (
                <>
                  {v.chargingAt}{" "}
                  <Link href={organisationPath(lang, id, `sessions/${vehicle.charging.session_id}`)} className={linkClass}>
                    {vehicle.charging.station}
                  </Link>
                </>
              ) : (
                v.away
              )}
            </p>
            {reservations.map((one) => (
              <p key={one.id} className="text-muted wrap-anywhere">
                {t.reservations.here}{" "}
                <Link href={organisationPath(lang, id, `stations/${one.station_id}`)} className={linkClass}>
                  {fill(t.reservations.place, { station: one.station, number: String(one.evse) })}
                </Link>{" "}
                {t.reservations.keptUntil} <LocalTime lang={lang} at={one.until} />
              </p>
            ))}
          </div>
        </div>
      </div>
      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="flex min-w-0 flex-col gap-8">
          <section className="flex flex-col gap-3">
            <h2 className={heading}>{w.title}</h2>
            {vehicle.timetable ? <Week t={t} lang={lang} timetable={vehicle.timetable} /> : <p className="text-muted">{w.none}</p>}
            {operator && (
              <Fresh>
                <details>
                  <summary className="w-fit cursor-pointer text-sm font-medium text-link underline-offset-4 hover:underline">{vehicle.timetable ? w.change : w.add}</summary>
                  <div className="mt-4">
                    <TimetableForm t={t} lang={lang} organisation={id} vehicle={vehicle.id} timetable={vehicle.timetable} />
                  </div>
                </details>
              </Fresh>
            )}
          </section>
          <section className="flex flex-col gap-3">
            <h2 className={heading}>{t.sessions.title}</h2>
            {sessions.length > 0 ? (
              <Sessions t={t} lang={lang} organisation={id} sessions={sessions} ofOneVehicle />
            ) : (
              <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{before ? v.end : v.noSessions}</p>
            )}
            <div className="flex flex-wrap gap-3">
              {before && (
                <Link href={path} className={buttonClass("secondary", "sm")}>
                  {v.newest}
                </Link>
              )}
              {sessions.length === PAGE && (
                <Link href={`${path}?before=${sessions[sessions.length - 1].id}`} className={buttonClass("secondary", "sm")}>
                  {v.older}
                </Link>
              )}
            </div>
          </section>
        </div>
        <div className="flex min-w-0 flex-col gap-8">
          {(vehicle.plate || vehicle.battery_kwh || vehicle.site || vehicle.timetable) && (
            <section className="flex flex-col gap-3">
              <h2 className={heading}>{v.details}</h2>
              <Rows
                rows={[
                  [w.next, vehicle.leaves_at && <LocalTime key="leaves" lang={lang} at={vehicle.leaves_at} />],
                  [
                    t.stays.needs,
                    vehicle.timetable &&
                      (vehicle.timetable.percent
                        ? percent(lang, vehicle.timetable.percent)
                        : fill(t.stays.needsValue, { kwh: String(vehicle.timetable.kwh) })),
                  ],
                  [v.plateShort, vehicle.plate],
                  [v.batteryShort, vehicle.battery_kwh && fill(v.holds, { kwh: String(vehicle.battery_kwh) })],
                  [v.keepsShort, vehicle.keeps_percent && percent(lang, vehicle.keeps_percent)],
                  [v.site, vehicle.site],
                ]}
              />
            </section>
          )}
          <section className="flex flex-col gap-3">
            <h2 className={heading}>{v.cards}</h2>
            {vehicle.cards.length > 0 ? (
              <ul className={`${cardClass} divide-y divide-line text-sm`}>
                {vehicle.cards.map((card) => (
                  <li key={card.id} className="px-4 py-2.5 wrap-anywhere">
                    {operator ? (
                      <Link href={`${cards}?${new URLSearchParams({ search: card.label })}`} className={linkClass}>
                        {card.label}
                      </Link>
                    ) : (
                      card.label
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted">{v.noCards}</p>
            )}
            {operator && (
              <div className="flex flex-col items-start gap-2 text-sm">
                <Link href={`${cards}?vehicle=${vehicle.id}`} className={linkClass}>
                  {v.addCard}
                </Link>
                <Link href={cards} className={linkClass}>
                  {v.giveCard}
                </Link>
              </div>
            )}
          </section>
          {operator && (
            <section className="flex flex-col gap-4">
              <h2 className={heading}>{v.change}</h2>
              <Fresh>
                <VehicleForm t={t} lang={lang} organisation={id} sites={sites.map(({ id, name }) => ({ id, name }))} vehicle={vehicle} />
              </Fresh>
              <div>
                <DeleteVehicleButton t={t} lang={lang} organisation={id} vehicle={vehicle} />
              </div>
            </section>
          )}
        </div>
      </div>
    </div>
  );
}
