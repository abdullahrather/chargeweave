import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Reading } from "@/lib/api/client";
import { organisationPath, permissionsOf } from "@/lib/organisations";
import { getSession, getSessionCosts, listPowerReasons, listReadings } from "@/lib/stations";
import { duration, energy, money, percent, power } from "@/lib/units";
import { Fresh } from "../../../../fresh";
import { Live } from "../../../../live";
import { LocalTime } from "../../../../local-time";
import { localeOf } from "../../../../locale";
import { cardClass, linkClass } from "../../../../styles";
import { Curve } from "../../../curve";
import { WishForm } from "../../../stay-forms";
import { SessionCost } from "../../../session-cost";
import { Back, Rows, StartedBy, State } from "../../../station-parts";
import { WhyPower } from "../../../why-power";

type Kind = "power" | "energy" | "battery";
type Props = PageProps<"/[lang]/organisations/[organisation]/sessions/[session]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const lang = await localeOf(params);
  const { organisation, session } = await params;
  const { station } = await getSession(lang, organisation, session);
  return { title: `${getDictionary(lang).sessions.one}: ${station}` };
}

export default async function SessionPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const s = t.sessions;
  const { organisation: id, session: sessionId } = await params;
  const may = await permissionsOf(lang, id);
  const [session, readings, reasons, costs] = await Promise.all([
    getSession(lang, id, sessionId),
    listReadings(lang, id, sessionId),
    listPowerReasons(lang, id, sessionId),
    // Technicians don't see what it costs.
    may("business.see") ? getSessionCosts(lang, id, sessionId) : null,
  ]);
  const going = !session.ended_at;
  const until = session.ended_at ?? readings.at(-1)?.at ?? session.started_at;
  const hours = (Date.parse(until) - Date.parse(session.started_at)) / 3_600_000;
  const reason = session.stop_reason && ((s.reasons as Record<string, string>)[session.stop_reason] ?? session.stop_reason);
  const cost = costs && (costs.results[0] ?? costs.so_far);
  const numbers: [string, string | null][] = [
    [s.energy, session.energy_wh === null ? "–" : energy(lang, session.energy_wh)],
    [s.returned, session.returned_wh > 0 ? energy(lang, session.returned_wh) : null],
    [s.duration, duration(session.started_at, until)],
    going
      ? session.returned_w
        ? [s.returnedPower, power(lang, session.returned_w)]
        : [s.power, session.power_w === null ? null : power(lang, session.power_w)]
      : [s.averagePower, session.energy_wh !== null && hours > 0 ? power(lang, session.energy_wh / hours) : null],
    [t.costs.title, cost && money(lang, cost.total, cost.currency)],
    [s.battery, session.soc === null ? null : percent(lang, session.soc)],
  ];
  return (
    <div className="flex flex-col gap-8">
      {/* The result comes a moment after the end. */}
      {(going || costs?.so_far) && <Live station={session.station_id} />}
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "sessions")}>{s.title}</Back>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <h1 className="text-2xl font-semibold tracking-tight">{s.one}</h1>
          {going && session.returned_w ? (
            <State tone="active">{t.circuits.states.gives}</State>
          ) : session.waits_until ? (
            <State tone="busy">{t.circuits.states.saves}</State>
          ) : (
            <State tone={going ? "active" : session.doubt ? "danger" : "off"}>{going ? s.ongoing : s.ended}</State>
          )}
        </div>
        {session.waits_until && (
          <p className="text-muted">
            {t.stays.waits} <LocalTime lang={lang} at={session.waits_until} />
          </p>
        )}
        {session.doubt && <p className="text-danger">{s[session.doubt]}</p>}
      </div>
      <dl className="flex flex-wrap gap-x-12 gap-y-5">
        {numbers
          .filter(([, value]) => value)
          .map(([label, value]) => (
            <div key={label} className="flex flex-col">
              <dt className="text-sm text-muted">{label}</dt>
              <dd className="text-2xl font-semibold tracking-tight">{value}</dd>
            </div>
          ))}
      </dl>
      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="flex min-w-0 flex-col gap-8">
          {costs && <SessionCost t={t} lang={lang} organisation={id} costs={costs} />}
          <WhyPower t={t} lang={lang} reasons={reasons} />
          <Curves t={t} lang={lang} startedAt={session.started_at} readings={readings} />
        </div>
        <section className="flex min-w-0 flex-col gap-3">
          <h2 className="text-lg font-semibold tracking-tight">{s.details}</h2>
          <Rows
            rows={[
              [
                s.station,
                <Link key="station" href={organisationPath(lang, id, `stations/${session.station_id}`)} className={linkClass}>
                  {session.station}
                </Link>,
              ],
              [s.point, session.evse],
              [
                s.vehicle,
                session.vehicle_id && (
                  <Link key="vehicle" href={organisationPath(lang, id, `vehicles/${session.vehicle_id}`)} className={linkClass}>
                    {session.vehicle}
                  </Link>
                ),
              ],
              [s.startedBy, (session.card || session.person || session.partner || session.card_number) && <StartedBy key="by" {...{ t, lang, organisation: id, session }} />],
              [s.startedAt, <LocalTime key="start" lang={lang} at={session.started_at} />],
              [s.endedAt, session.ended_at && <LocalTime key="end" lang={lang} at={session.ended_at} />],
              [s.reason, reason],
              [
                t.stays.leavesAt,
                session.wish && (
                  <span key="leaves" className="flex flex-col">
                    <LocalTime lang={lang} at={session.wish.leaves_at} />
                    {session.wish.source !== "hand" && <span className="text-sm text-muted">{session.wish.source === "site" ? t.stays.usual : t.stays.byTimetable}</span>}
                  </span>
                ),
              ],
              [t.stays.needs, session.wish && (
                <span key="needs" className="flex flex-col">
                  {fill(t.stays.needsValue, { kwh: String(session.wish.kwh) })}
                  {session.wish.percent && <span className="text-sm text-muted">{fill(t.stays.toPercent, { percent: percent(lang, session.wish.percent) })}</span>}
                  {session.wish.level_unknown && <span className="text-sm text-muted">{t.stays.levelUnknown}</span>}
                </span>
              )],
            ]}
          />
          {may("fleet.manage") && going && (
            <Fresh>
              <WishForm t={t} lang={lang} organisation={id} session={session.id} wish={session.wish} />
            </Fresh>
          )}
          {may("stations.operate") && (
            <Link href={`${organisationPath(lang, id, `stations/${session.station_id}/messages`)}?session=${session.id}`} className={`${linkClass} self-start text-sm`}>
              {t.messages.ofSession}
            </Link>
          )}
        </section>
      </div>
    </div>
  );
}

function Curves({ t, lang, startedAt, readings }: { t: Dictionary; lang: Locale; startedAt: string; readings: Reading[] }) {
  const s = t.sessions;
  // Many stations say each time that nothing came back.
  const returned = readings.some(({ returned_wh, returned_w }) => returned_wh || returned_w);
  const curves: { title: string; kind: Kind; name: Exclude<keyof Reading, "at"> }[] = [
    { title: s.powerCurve, kind: "power", name: "power_w" },
    { title: s.energyCurve, kind: "energy", name: "energy_wh" },
    { title: s.batteryCurve, kind: "battery", name: "soc" },
  ];
  if (returned)
    curves.push(
      { title: s.returnedPowerCurve, kind: "power", name: "returned_w" },
      { title: s.returnedCurve, kind: "energy", name: "returned_wh" },
    );
  // A line needs two points.
  const drawn = curves
    .map((curve) => ({ ...curve, readings: readings.flatMap(({ at, [curve.name]: value }) => (value === null ? [] : [{ at, value }])) }))
    .filter((curve) => curve.readings.length > 1);
  if (drawn.length === 0) return <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{s.noCurve}</p>;
  // A station's clock may put a reading before the start.
  const from = Date.parse(readings[0].at) < Date.parse(startedAt) ? readings[0].at : startedAt;
  const common = { t, lang, from, to: readings[readings.length - 1].at };
  const [first, ...others] = drawn;
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <Curve {...common} {...first} tall />
      {others.length > 0 && (
        <div className="grid gap-4 md:grid-cols-2">
          {others.map((curve) => (
            <Curve key={curve.name} {...common} {...curve} />
          ))}
        </div>
      )}
      <details className={`${cardClass} text-sm`}>
        <summary className="cursor-pointer px-5 py-3 font-medium">{fill(s.asTable, { count: String(readings.length) })}</summary>
        <div className="max-h-96 overflow-auto border-t border-line" tabIndex={0} role="region" aria-label={s.table}>
          <table className="w-full text-right tabular-nums">
            <thead className="text-muted">
              <tr>
                <Head left>{s.time}</Head>
                {drawn.map(({ name, title }) => (
                  <Head key={name}>{title}</Head>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {readings.map((reading) => (
                <tr key={reading.at}>
                  <td className="px-5 py-2 text-left">
                    <LocalTime lang={lang} at={reading.at} />
                  </td>
                  {drawn.map(({ kind, name }) => (
                    <td key={name} className="px-5 py-2">
                      {valueOf(lang, reading[name], kind)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}

function Head({ left = false, children }: { left?: boolean; children: ReactNode }) {
  return (
    <th scope="col" className={`px-5 py-2 font-medium ${left ? "text-left" : ""}`}>
      {children}
    </th>
  );
}

function valueOf(lang: Locale, value: number | null, kind: Kind): string {
  return value === null ? "–" : { power, energy, battery: percent }[kind](lang, value);
}
