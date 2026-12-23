import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { circuitTree, phasesOf } from "@/lib/circuits";
import { organisationPath } from "@/lib/organisations";
import { getSite, listCircuits, listStations, mayOperate } from "@/lib/stations";
import { LocalTime } from "../../../../../local-time";
import { localeOf } from "../../../../../locale";
import { cardClass, linkClass } from "../../../../../styles";
import { AddCircuitForm, ChangeCircuit } from "../../../../circuit-forms";
import { Back } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/sites/[site]/circuits">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).circuits.title };
}

export default async function CircuitsPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const c = t.circuits;
  const { organisation: id, site: siteId } = await params;
  const [site, circuits, stations, operator] = await Promise.all([
    getSite(lang, id, siteId),
    listCircuits(lang, id, siteId),
    listStations(lang, id, [siteId]),
    mayOperate(lang, id),
  ]);
  const at = Map.groupBy(stations, ({ wiring }) => wiring?.circuit_id);
  const loose = at.get(undefined) ?? [];
  const number = new Intl.NumberFormat(lang, { maximumFractionDigits: 1 });
  const common = { t, lang, organisation: id, site: siteId };
  const names = (of: typeof stations) => (
    <ul className="flex flex-col gap-1 text-sm">
      {of.map((station) => (
        <li key={station.id} className="flex flex-wrap items-baseline justify-between gap-x-4">
          <Link href={organisationPath(lang, id, `stations/${station.id}`)} className={`${linkClass} wrap-anywhere`}>
            {station.name}
          </Link>
          {station.wiring && (
            <span className="text-muted tabular-nums">
              {fill(c.wired, { amps: String(station.wiring.amps), phases: phasesOf(station.wiring.phases) })}
            </span>
          )}
        </li>
      ))}
    </ul>
  );
  return (
    <div className="flex flex-col gap-8">
      <div className="flex max-w-2xl flex-col gap-3">
        <Back href={organisationPath(lang, id, "stations")}>{t.stations.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{fill(c.of, { name: site.name })}</h1>
        <p className="text-muted">{c.intro}</p>
      </div>
      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="flex min-w-0 flex-col gap-8">
          {circuits.length === 0 ? (
            <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{c.empty}</p>
          ) : (
            <ul className="flex flex-col gap-3">
              {circuitTree(circuits).map(({ circuit, depth }) => (
                <li key={circuit.id} style={{ marginInlineStart: `${Math.min(depth, 4) * 1.5}rem` }} className={depth ? "border-s-2 border-line ps-3" : undefined}>
                  <section className={`${cardClass} flex flex-col gap-3 p-5`}>
                    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                      <h2 className="font-semibold tracking-tight wrap-anywhere">{circuit.name}</h2>
                      <span className="font-medium tabular-nums">{fill(c.limit, { amps: String(circuit.amps) })}</span>
                    </div>
                    {circuit.building_amps !== null && (
                      <p className="flex flex-wrap items-baseline justify-between gap-x-4 text-sm">
                        <span>{fill(c.building, { amps: String(circuit.building_amps) })}</span>
                        <span className="text-muted tabular-nums">
                          {circuit.measured ? (
                            <>
                              {circuit.measured.amps.map((amps) => number.format(amps)).join(" / ")} A, <LocalTime lang={lang} at={circuit.measured.at} />
                            </>
                          ) : (
                            c.notMeasured
                          )}
                        </span>
                      </p>
                    )}
                    {at.has(circuit.id) && names(at.get(circuit.id)!)}
                    {operator && <ChangeCircuit {...common} circuit={circuit} />}
                  </section>
                </li>
              ))}
            </ul>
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
          <section className="flex flex-col gap-4">
            <h2 className="text-lg font-semibold tracking-tight">{c.add}</h2>
            <AddCircuitForm {...common} circuits={circuits} />
          </section>
        )}
      </div>
    </div>
  );
}
