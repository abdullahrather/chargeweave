import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { circuitTree, phasesOf } from "@/lib/circuits";
import { getOrganisation, organisationPath } from "@/lib/organisations";
import { getSite, getSitePower, listBatteries, listCircuits, listStations, mayOperate } from "@/lib/stations";
import { amps, power as kilowatts } from "@/lib/units";
import { Fresh } from "../../../../../fresh";
import { Live } from "../../../../../live";
import { LocalTime } from "../../../../../local-time";
import { localeOf } from "../../../../../locale";
import { cardClass, linkClass } from "../../../../../styles";
import { AddCircuitForm, ChangeCircuit } from "../../../../circuit-forms";
import { StayForm, TariffForm } from "../../../../stay-forms";
import { BatteryLine, Legend, Phases, PointLimit } from "../../../../circuit-parts";
import { Back } from "../../../../station-parts";

const VOLTS = 230;

/** What a roof gives beyond what the building takes, in watts. */
const leftOver = (amps: number[]) => -VOLTS * amps.reduce((sum, one) => sum + one, 0);

/** A circuit that was added a moment ago. */
const nothing = { circuit_id: "", used: [0, 0, 0], given: [0, 0, 0] };

type Props = PageProps<"/[lang]/organisations/[organisation]/sites/[site]/circuits">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).circuits.title };
}

export default async function CircuitsPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const c = t.circuits;
  const { organisation: id, site: siteId } = await params;
  const [site, circuits, batteries, stations, power, operator] = await Promise.all([
    getSite(lang, id, siteId),
    listCircuits(lang, id, siteId),
    listBatteries(lang, id, siteId),
    listStations(lang, id, [siteId]),
    getSitePower(lang, id, siteId),
    mayOperate(lang, id),
  ]);
  const technician = (await getOrganisation(lang, id)).role === "technician";
  const batteryOn = new Map(batteries.map((battery) => [battery.circuit_id, battery]));
  const carries = new Map(power.circuits.map((one) => [one.circuit_id, one]));
  const points = Map.groupBy(power.points, (point) => point.station_id);
  const at = Map.groupBy(stations, ({ wiring }) => wiring?.circuit_id);
  const loose = at.get(undefined) ?? [];
  const common = { t, lang, organisation: id, site: siteId };
  const names = (of: typeof stations) => (
    <ul className="flex flex-col divide-y divide-line text-sm">
      {of.map((station) => (
        <li key={station.id} className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1 py-2">
          <div className="flex min-w-0 flex-col">
            <Link href={organisationPath(lang, id, `stations/${station.id}`)} className={`${linkClass} wrap-anywhere`}>
              {station.name}
            </Link>
            {station.wiring && (
              <span className="text-muted tabular-nums">
                {fill(c.wired, { amps: String(station.wiring.amps), phases: phasesOf(station.wiring.phases) })}
              </span>
            )}
          </div>
          <ul className="flex flex-col gap-1">
            {(points.get(station.id) ?? []).map((point, _, all) => (
              <PointLimit key={point.evse} t={t} lang={lang} point={point} several={all.length > 1} />
            ))}
          </ul>
        </li>
      ))}
    </ul>
  );
  return (
    <div className="flex flex-col gap-8">
      <Live />
      <div className="flex max-w-2xl flex-col gap-3">
        <Back href={organisationPath(lang, id, "stations")}>{t.stations.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{fill(c.of, { name: site.name })}</h1>
        <p className="text-muted">{c.intro}</p>
        {circuits.length > 0 && !technician && (
          <Link href={organisationPath(lang, id, `sites/${siteId}/what-if`)} className={`${linkClass} self-start`}>
            {t.whatIf.open}
          </Link>
        )}
      </div>
      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="flex min-w-0 flex-col gap-8">
          {circuits.length === 0 ? (
            <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{c.empty}</p>
          ) : (
            <div className="flex flex-col gap-4">
              <Legend t={t} />
              <ul className="flex flex-col gap-3">
                {circuitTree(circuits).map(({ circuit, depth }) => (
                  <li key={circuit.id} style={{ marginInlineStart: `${Math.min(depth, 4) * 1.5}rem` }} className={depth ? "border-s-2 border-line ps-3" : undefined}>
                    <section className={`${cardClass} flex flex-col gap-3 p-5`}>
                      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                        <h2 className="font-semibold tracking-tight wrap-anywhere">{circuit.name}</h2>
                        <span className="font-medium tabular-nums">{fill(c.limit, { amps: String(circuit.amps) })}</span>
                      </div>
                      <Phases t={t} lang={lang} circuit={circuit} power={carries.get(circuit.id) ?? nothing} />
                      {circuit.building_amps !== null && (
                        <p className="flex flex-wrap items-baseline justify-between gap-x-4 text-sm">
                          <span>{fill(c.building, { amps: String(circuit.building_amps) })}</span>
                          <span className="text-muted tabular-nums">
                            {circuit.measured ? (
                              <>
                                {circuit.measured.amps.map((one) => amps(lang, one)).join(" / ")}, <LocalTime lang={lang} at={circuit.measured.at} />
                              </>
                            ) : (
                              c.notMeasured
                            )}
                          </span>
                        </p>
                      )}
                      {circuit.measured && leftOver(circuit.measured.amps) > 0 && (
                        <p className="text-sm font-medium tabular-nums">{fill(t.solar.leftOver, { power: kilowatts(lang, leftOver(circuit.measured.amps)) })}</p>
                      )}
                      {batteryOn.has(circuit.id) && <BatteryLine t={t} lang={lang} battery={batteryOn.get(circuit.id)!} />}
                      {at.has(circuit.id) && names(at.get(circuit.id)!)}
                      {operator && (
                        <Fresh>
                          <ChangeCircuit {...common} circuit={circuit} battery={batteryOn.get(circuit.id)} />
                        </Fresh>
                      )}
                    </section>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {loose.length > 0 && (
            <section className="flex flex-col gap-3">
              <div className="flex flex-col gap-1">
                <h2 className="text-lg font-semibold tracking-tight">{c.loose}</h2>
                <p className="text-sm text-muted">{c.looseText}</p>
              </div>
              {names(loose)}
            </section>
          )}
        </div>
        {operator && (
          <div className="flex flex-col gap-10">
            <section className="flex flex-col gap-4">
              <h2 className="text-lg font-semibold tracking-tight">{c.add}</h2>
              <AddCircuitForm {...common} circuits={circuits} />
            </section>
            {circuits.length > 0 && (
              <section className="flex flex-col gap-4">
                <div className="flex flex-col gap-1">
                  <h2 className="text-lg font-semibold tracking-tight">{t.stays.title}</h2>
                  <p className="text-sm text-muted">{t.stays.text}</p>
                </div>
                <StayForm {...common} stay={site.stay} />
              </section>
            )}
            {site.tariff && circuits.some((circuit) => circuit.building_amps !== null) && (
              <section className="flex flex-col gap-4">
                <div className="flex flex-col gap-1">
                  <h2 className="text-lg font-semibold tracking-tight">{t.solar.title}</h2>
                  <p className="text-sm text-muted">{t.solar.text}</p>
                </div>
                <TariffForm {...common} tariff={site.tariff} />
              </section>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
