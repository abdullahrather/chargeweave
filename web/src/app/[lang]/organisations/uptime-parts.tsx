import Link from "next/link";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Downtime, Maintenance, Uptime } from "@/lib/api/client";
import { monthName, spent, uptimePercent } from "@/lib/units";
import { around, piecesOf } from "@/lib/uptime-strip";
import { LocalTime } from "../local-time";
import { buttonClass, cardClass, linkClass } from "../styles";
import { EndMaintenanceButton } from "./maintenance-forms";

const TONES = { up: "bg-success", offline: "bg-muted", faulted: "bg-danger", unavailable: "bg-primary" };

/** From one month to the next, but not into the future. */
export function MonthChoice({ t, lang, path, month, now }: { t: Dictionary; lang: Locale; path: string; month: string; now: string }) {
  const { before, after } = around(month);
  const to = (other: string, arrow: string) => (
    <Link href={`${path}?month=${other}`} aria-label={monthName(lang, other)} className={buttonClass("secondary", "sm")}>
      {arrow}
    </Link>
  );
  return (
    <nav aria-label={t.revenue.month} className="flex items-center gap-2">
      {to(before, "←")}
      <span className="px-2 text-lg font-semibold">{monthName(lang, month)}</span>
      {month < now && to(after, "→")}
    </nav>
  );
}

export function Figures({ t, lang, uptime }: { t: Dictionary; lang: Locale; uptime: Uptime }) {
  const u = t.uptime;
  return (
    <dl className="flex flex-wrap gap-x-12 gap-y-5">
      {[
        [u.title, uptimePercent(lang, uptime.percent)],
        [u.down, spent(uptime.down_seconds)],
        [u.planned, spent(uptime.maintenance_seconds)],
      ].map(([label, value]) => (
        <div key={label} className="flex flex-col">
          <dt className="text-sm text-muted">{label}</dt>
          <dd className="text-2xl font-semibold tracking-tight tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

type Row = Uptime & { key: string; name: string; href?: string; detail?: string };

/** Sites, or charging points. */
export function UptimeTable({ t, lang, label, rows }: { t: Dictionary; lang: Locale; label: string; rows: Row[] }) {
  const u = t.uptime;
  const cell = "px-4 py-3 whitespace-nowrap";
  return (
    <div className={`${cardClass} relative overflow-x-auto`} tabIndex={0} role="region" aria-label={label}>
      <table className="w-full text-right tabular-nums">
        <thead className="border-b border-line text-sm text-muted">
          <tr>
            <th scope="col" className={`${cell} text-left font-medium`}>
              {label}
            </th>
            {[u.title, u.down, u.planned].map((name) => (
              <th key={name} scope="col" className={`${cell} font-medium`}>
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((row) => (
            <tr key={row.key}>
              <th scope="row" className="min-w-40 px-4 py-3 text-left font-normal wrap-anywhere">
                {row.href ? (
                  <Link href={row.href} className={linkClass}>
                    {row.name}
                  </Link>
                ) : (
                  row.name
                )}
                {row.detail && <span className="block text-sm text-muted">{row.detail}</span>}
              </th>
              <td className={`${cell} font-medium`}>{uptimePercent(lang, row.percent)}</td>
              <td className={cell}>{spent(row.down_seconds)}</td>
              <td className={cell}>{spent(row.maintenance_seconds)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** The month as a strip. The same is in words in the list below it, so screen readers skip this. */
export function Strip({ month, evse, since, now, downtimes }: { month: string; evse: number; since: string; now: number; downtimes: Downtime[] }) {
  return (
    <div aria-hidden className="relative h-8 overflow-hidden rounded-md bg-hover">
      {piecesOf({ month, evse, since, now }, downtimes).map(({ kind, left, width }, at) => (
        // Even a minute should be seen.
        <span key={at} className={`absolute inset-y-0 ${TONES[kind]} ${kind === "up" ? "" : "min-w-0.5"}`} style={{ left: `${left}%`, width: `${width}%` }} />
      ))}
    </div>
  );
}

export function Legend({ t }: { t: Dictionary }) {
  const names = { up: t.uptime.up, ...t.uptime.states };
  return (
    <ul aria-hidden className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted">
      {(["up", "faulted", "unavailable", "offline"] as const).map((kind) => (
        <li key={kind} className="flex items-center gap-2">
          <span className={`size-2.5 rounded-xs ${TONES[kind]}`} />
          {names[kind]}
        </li>
      ))}
    </ul>
  );
}

export function Downtimes({ t, lang, downtimes }: { t: Dictionary; lang: Locale; downtimes: Downtime[] }) {
  const u = t.uptime;
  return (
    <ul className={`${cardClass} divide-y divide-line`}>
      {downtimes.map((one) => (
        <li key={`${one.state} ${one.evse} ${one.connector} ${one.began_at}`} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 px-5 py-3.5">
          <div className="flex min-w-0 flex-col">
            <span className="flex items-center gap-2 font-medium">
              <span aria-hidden className={`size-2 shrink-0 rounded-full ${TONES[one.state]}`} />
              {u.states[one.state]}
              {one.evse !== null && <span className="font-normal text-muted">{fill(u.connector, { point: String(one.evse), connector: String(one.connector) })}</span>}
            </span>
            {one.error && <span className="text-sm text-muted wrap-anywhere">{fill(t.stations.error, { error: one.error })}</span>}
          </div>
          <span className="text-sm text-muted">
            <LocalTime lang={lang} at={one.began_at} /> – {one.ended_at ? <LocalTime lang={lang} at={one.ended_at} /> : u.now}
          </span>
        </li>
      ))}
    </ul>
  );
}

export function MaintenanceList({ t, lang, organisation, planned, now, operator }: { t: Dictionary; lang: Locale; organisation: string; planned: Maintenance[]; now: number; operator: boolean }) {
  return (
    <ul className={`${cardClass} divide-y divide-line`}>
      {planned.map((one) => {
        const name = one.station ? `${one.station}, ${one.site}` : one.site;
        return (
          <li key={one.id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 px-5 py-3.5">
            <div className="flex min-w-0 flex-col">
              <span className="font-medium wrap-anywhere">{name}</span>
              <span className="text-sm text-muted wrap-anywhere">{one.reason}</span>
              <span className="text-sm text-muted">
                <LocalTime lang={lang} at={one.begins_at} /> – <LocalTime lang={lang} at={one.ends_at} />
              </span>
            </div>
            {operator && Date.parse(one.ends_at) > now && (
              <EndMaintenanceButton t={t} lang={lang} organisation={organisation} maintenance={one.id} name={name} begun={Date.parse(one.begins_at) <= now} />
            )}
          </li>
        );
      })}
    </ul>
  );
}
