import Link from "next/link";
import type { ReactNode } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { ChargingSession, Station } from "@/lib/api/client";
import { organisationPath } from "@/lib/organisations";
import { duration, energy, money, percent, power } from "@/lib/units";
import { LocalTime } from "../local-time";
import { cardClass, linkClass } from "../styles";
import { State } from "./state";

export { State };

export function Online({ t, station }: { t: Dictionary; station: Station }) {
  if (station.online) return <State tone="free">{t.stations.online}</State>;
  return <State tone="off">{station.last_seen_at ? t.stations.offline : t.stations.never}</State>;
}

/** A way back to the page above. */
export function Back({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link href={href} className={`${linkClass} inline-flex items-center gap-1.5 self-start text-sm`}>
      <svg aria-hidden viewBox="0 0 20 20" className="size-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="m12 5-5 5 5 5" />
      </svg>
      {children}
    </Link>
  );
}

/** How full the battery is, or a plug where nobody knows. */
export function Battery({ t, lang, session }: { t: Dictionary; lang: Locale; session?: Pick<ChargingSession, "soc"> | null }) {
  const level = session?.soc ?? null;
  const known = level !== null;
  return (
    <span
      role={known ? "img" : undefined}
      aria-label={known ? fill(t.stations.battery, { percent: percent(lang, level) }) : undefined}
      aria-hidden={known ? undefined : true}
      className="relative flex size-16 shrink-0 items-center justify-center"
    >
      <svg viewBox="0 0 64 64" className="absolute inset-0 -rotate-90" fill="none" strokeWidth="5">
        <circle cx="32" cy="32" r="28" className="stroke-line" />
        {known && (
          <circle
            cx="32"
            cy="32"
            r="28"
            pathLength="100"
            strokeDasharray={`${Math.min(100, Math.max(0, level))} 100`}
            className="stroke-primary transition-[stroke-dasharray] duration-700"
          />
        )}
      </svg>
      {known ? (
        <span className="text-sm font-semibold tabular-nums">{percent(lang, level)}</span>
      ) : (
        <svg viewBox="0 0 24 24" className={`size-6 ${session ? "text-primary" : "text-muted"}`} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4" />
        </svg>
      )}
    </span>
  );
}

/** Facts with their names, one below the other. Those that aren't known are left out. */
export function Rows({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className={`${cardClass} divide-y divide-line text-sm`}>
      {rows
        .filter(([, value]) => value)
        .map(([label, value]) => (
          <div key={label} className="flex justify-between gap-6 px-4 py-2.5">
            <dt className="shrink-0 text-muted">{label}</dt>
            <dd className="min-w-0 text-right wrap-anywhere">{value}</dd>
          </div>
        ))}
    </dl>
  );
}

export function Sessions({
  t,
  lang,
  organisation,
  sessions,
  ofOneStation = false,
  ofOneVehicle = false,
}: {
  t: Dictionary;
  lang: Locale;
  organisation: string;
  sessions: ChargingSession[];
  ofOneStation?: boolean;
  ofOneVehicle?: boolean;
}) {
  const cell = "px-5 py-3.5 align-top";
  const whose = (session: ChargingSession) => (
    <>
      {session.vehicle_id && !ofOneVehicle && (
        <Link href={organisationPath(lang, organisation, `vehicles/${session.vehicle_id}`)} className={`${linkClass} block w-fit text-sm`}>
          {session.vehicle}
        </Link>
      )}
      <StartedBy {...{ t, lang, organisation, session }} />
    </>
  );
  return (
    <div className={`${cardClass} overflow-hidden`}>
      <table className="w-full text-left">
        <thead className="border-b border-line text-sm text-muted">
          <tr>
            <th scope="col" className="px-5 py-2.5 font-medium">{ofOneStation ? t.sessions.point : t.sessions.station}</th>
            <th scope="col" className="px-5 py-2.5 font-medium">{t.sessions.time}</th>
            <th scope="col" className="px-5 py-2.5 text-right font-medium">{t.sessions.energy}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {sessions.map((session) => {
            const point = session.evse === null ? null : fill(t.stations.point, { number: String(session.evse) });
            return (
              <tr key={session.id}>
                <td className={`${cell} wrap-anywhere`}>
                  {ofOneStation ? (
                    <>
                      {point ?? session.station}
                      {whose(session)}
                    </>
                  ) : (
                    <>
                      <Link href={organisationPath(lang, organisation, `stations/${session.station_id}`)} className={linkClass}>
                        {session.station}
                      </Link>
                      {point && <span className="block text-sm text-muted">{point}</span>}
                      {whose(session)}
                    </>
                  )}
                </td>
                <td className={cell}>
                  <Link href={organisationPath(lang, organisation, `sessions/${session.id}`)} className={linkClass}>
                    <LocalTime lang={lang} at={session.started_at} />
                  </Link>
                  <span className="block text-sm text-muted">
                    {session.ended_at ? duration(session.started_at, session.ended_at) : t.sessions.ongoing}
                  </span>
                  {session.doubt && <span className="block text-sm text-danger">{t.sessions[session.doubt]}</span>}
                </td>
                <td className={`${cell} text-right tabular-nums`}>
                  {session.energy_wh === null ? "–" : energy(lang, session.energy_wh)}
                  {!session.ended_at && session.power_w !== null && (
                    <span className="block text-sm text-muted">{power(lang, session.power_w)}</span>
                  )}
                  {session.cost && <span className="block text-sm text-muted">{money(lang, session.cost.amount, session.cost.currency)}</span>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/** The card a session was started with, the person who pressed start, or the partner whose driver it is. */
export function StartedBy({ t, lang, organisation, session }: { t: Dictionary; lang: Locale; organisation: string; session: ChargingSession }) {
  const name = session.card ?? session.person ?? (session.partner && fill(t.sessions.partner, { name: session.partner }));
  if (name) return <span className="block text-sm text-muted">{name}</span>;
  if (!session.card_number) return null;
  return (
    <span className="block text-sm text-muted">
      {t.sessions.unknownCard}{" "}
      <Link
        href={`${organisationPath(lang, organisation, "cards")}?number=${encodeURIComponent(session.card_number)}`}
        aria-label={fill(t.sessions.addCard, { number: session.card_number })}
        className={`${linkClass} font-mono`}
      >
        {session.card_number}
      </Link>
    </span>
  );
}

/** The same stations as a list or on the map. */
export function Views({ t, stations, current }: { t: Dictionary; stations: string; current: "list" | "map" }) {
  const views = [
    { name: "list", href: stations, label: t.map.list },
    { name: "map", href: `${stations}/map`, label: t.map.map },
  ];
  return (
    <nav aria-label={t.map.views} className="flex rounded-lg border border-line bg-surface p-0.5 text-sm font-medium">
      {views.map(({ name, href, label }) => (
        <Link
          key={name}
          href={href}
          aria-current={name === current ? "page" : undefined}
          className="rounded-md px-3 py-1.5 text-muted transition-colors hover:text-foreground aria-[current]:bg-hover aria-[current]:text-foreground"
        >
          {label}
        </Link>
      ))}
    </nav>
  );
}
