import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { fill, getDictionary } from "@/i18n/dictionaries";
import type { Usage } from "@/lib/api/client";
import { organisationPath } from "@/lib/organisations";
import { todayInGermany } from "@/lib/price-days";
import { listSites } from "@/lib/stations";
import { dayRange, energy, money, shortDay, spent, uptimePercent } from "@/lib/units";
import { getUsage } from "@/lib/usage";
import { change, chosenPeriod, daysIn, daysLater, endsOf, sitesOf, ticksOf } from "@/lib/usage-days";
import { localeOf, queryValue } from "../../../locale";
import { buttonClass, cardClass, inputClass, linkClass } from "../../../styles";
import { Bars } from "../../bars";
import { BusyHours } from "../../busy-hours";

type Props = PageProps<"/[lang]/organisations/[organisation]/analytics">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).analytics.title };
}

export default async function AnalyticsPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const a = t.analytics;
  const { organisation: id } = await params;
  const [first, last, step, wanted] = await Promise.all(["first", "last", "step", "site"].map((name) => queryValue(searchParams, name)));
  await connection();
  const today = todayInGermany(new Date());
  const period = chosenPeriod({ first, last, step }, today);
  const sites = await listSites(lang, id);
  const site = sites.find((one) => one.id === wanted)?.id;
  const usage = await getUsage(lang, id, period, site);
  const days = daysIn(period);
  const path = organisationPath(lang, id, "analytics");
  const query = (days: { first: string; last: string }) => new URLSearchParams({ first: days.first, last: days.last, ...(site && { site }) });
  const count = new Intl.NumberFormat(lang);

  const ends = endsOf(usage.periods.map(({ begins_on }) => begins_on), usage.last);
  const ticks = ticksOf(usage.periods.length, period.step);
  const month = new Intl.DateTimeFormat(lang, { month: usage.periods.length > 6 ? "narrow" : "short", timeZone: "UTC" });
  const barsOf = <T extends { begins_on: string }>(periods: T[], value: (one: T) => number, write: (one: T) => string) =>
    periods.map((one, i) => ({
      value: value(one),
      written: write(one),
      name: dayRange(lang, one.begins_on, ends[i]),
      ...(ticks[i] && { tick: period.step === "month" ? month.format(Date.parse(one.begins_on)) : shortDay(lang, one.begins_on) }),
    }));

  const latest = usage.periods.length - 1;

  const { total, before, uptime } = usage;
  const earned = usage.revenue ?? [];
  const ofSites = sitesOf(usage);
  const back = total.returned_wh > 0 || before.returned_wh > 0;
  const used = [a.energy, t.sessions.title, a.connected, ...(back ? [t.sessions.returned] : [])];
  const cellsOf = (one: Usage) => [energy(lang, one.energy_wh), count.format(one.sessions), spent(one.connected_seconds), ...(back ? [energy(lang, one.returned_wh)] : [])];
  const figures = [
    { label: a.energy, value: energy(lang, total.energy_wh), change: change(lang, total.energy_wh, before.energy_wh) },
    { label: t.sessions.title, value: count.format(total.sessions), change: change(lang, total.sessions, before.sessions) },
    { label: a.connected, value: spent(total.connected_seconds), change: change(lang, total.connected_seconds, before.connected_seconds) },
    ...(back ? [{ label: t.sessions.returned, value: energy(lang, total.returned_wh), change: change(lang, total.returned_wh, before.returned_wh) }] : []),
    ...earned.map(({ currency, total, tax, before }) => ({ label: a.revenue, value: money(lang, total - tax, currency), change: change(lang, total - tax, before.total - before.tax) })),
  ];
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-1">
        <h1 className="text-xl font-semibold tracking-tight">{a.title}</h1>
        <p className="max-w-2xl text-muted">{a.intro}</p>
      </div>
      <div className="flex flex-col gap-4">
        <nav aria-label={a.period} className="flex flex-wrap gap-2">
          {[7, 30, 90, 365].map((number) => {
            const recent = { first: daysLater(today, 1 - number), last: today };
            const current = recent.first === period.first && recent.last === period.last;
            return (
              <Link key={number} href={`${path}?${query(recent)}`} aria-current={current ? "true" : undefined} className={`${buttonClass("secondary", "sm")} aria-[current]:ring-2 aria-[current]:ring-link`}>
                {fill(a.lastDays, { count: String(number) })}
              </Link>
            );
          })}
        </nav>
        {/* A link to another period fills the fields anew. */}
        <form key={`${period.first} ${period.last} ${period.step} ${site}`} action={path} className="flex flex-wrap items-end gap-3">
          {(["first", "last"] as const).map((name) => (
            <label key={name} className="flex basis-40 flex-col gap-1.5 text-sm font-medium max-sm:flex-1">
              {a[name]}
              <input type="date" name={name} required max={today} defaultValue={period[name]} className={inputClass} />
            </label>
          ))}
          <label className="flex basis-32 flex-col gap-1.5 text-sm font-medium max-sm:basis-full">
            {a.step}
            <select name="step" defaultValue={period.step} className={inputClass}>
              {(["day", "week", "month"] as const).map((step) => (
                <option key={step} value={step}>
                  {a.steps[step]}
                </option>
              ))}
            </select>
          </label>
          <label className="flex min-w-0 flex-1 basis-48 flex-col max-sm:basis-full gap-1.5 text-sm font-medium">
            {a.site}
            <select name="site" defaultValue={site ?? ""} className={inputClass}>
              <option value="">{a.allSites}</option>
              {sites.map(({ id, name }) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <button className={buttonClass("secondary")}>{a.show}</button>
        </form>
      </div>
      {site && (
        <div className="flex flex-wrap gap-x-6 gap-y-2">
          <Link href={organisationPath(lang, id, `analytics/forecast/${site}`)} className={linkClass}>
            {t.forecast.open}
          </Link>
          <Link href={organisationPath(lang, id, `analytics/growth/${site}`)} className={linkClass}>
            {t.growth.open}
          </Link>
        </div>
      )}
      <dl className="flex flex-wrap gap-x-12 gap-y-5">
        {figures.map(({ label, value, change }) => (
          <div key={`${label} ${value}`} className="flex flex-col">
            <dt className="text-sm text-muted">{label}</dt>
            <dd className="text-2xl font-semibold tracking-tight">{value}</dd>
            {change && <dd className="text-sm text-muted">{fill(days === 1 ? a.changeOneDay : a.change, { change, count: String(days) })}</dd>}
          </div>
        ))}
        {uptime.points > 0 && (
          <div className="flex flex-col">
            <dt className="text-sm text-muted">{t.uptime.title}</dt>
            <dd className="text-2xl font-semibold tracking-tight">{uptimePercent(lang, uptime.percent)}</dd>
            {uptime.before && <dd className="text-sm text-muted">{fill(a.uptimeBefore, { percent: uptimePercent(lang, uptime.before) })}</dd>}
          </div>
        )}
      </dl>
      {total.sessions === 0 && <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{a.none}</p>}
      {(total.sessions > 0 || earned.length > 0) && (
        // One that is left over takes the whole width.
        <div className="grid gap-6 lg:grid-cols-2 lg:[&>:last-child:nth-child(odd)]:col-span-2">
          {total.sessions > 0 && (
            <>
              <Bars lang={lang} title={a.energy} unit="kWh" first={latest} bars={barsOf(usage.periods, (one) => one.energy_wh / 1000, (one) => energy(lang, one.energy_wh))} />
              <Bars lang={lang} title={t.sessions.title} first={latest} least={4} bars={barsOf(usage.periods, (one) => one.sessions, (one) => count.format(one.sessions))} />
            </>
          )}
          {earned.map(({ currency, periods }) => (
            <Bars key={currency} lang={lang} title={a.revenue} unit={currency} first={latest} bars={barsOf(periods, (one) => (one.total - one.tax) / 100, (one) => money(lang, one.total - one.tax, currency))} />
          ))}
        </div>
      )}
      {usage.hours.some(({ cars }) => cars > 0) && <BusyHours t={t} lang={lang} hours={usage.hours} />}
      {!site && ofSites.length > 0 && (
        <Table
          title={a.bySite}
          columns={[a.site, ...used, ...(earned.length > 0 ? [a.revenue] : []), ...(uptime.points > 0 ? [t.uptime.title] : [])]}
          rows={ofSites.map((one) => ({
            key: one.id,
            name: one.name,
            // One that was deleted has no report of its own any more.
            href: sites.some(({ id }) => id === one.id) ? `${path}?${new URLSearchParams({ ...period, site: one.id })}` : undefined,
            cells: [
              ...cellsOf(one.usage),
              ...(earned.length > 0 ? [one.earned.map(({ net, currency }) => money(lang, net, currency)).join(" + ") || "–"] : []),
              ...(uptime.points > 0 ? [uptimePercent(lang, one.uptime)] : []),
            ],
          }))}
        />
      )}
      {total.sessions > 0 && (
        <>
          <Table
            title={a.topStations}
            columns={[a.station, ...used]}
            rows={usage.stations.map((one) => ({ key: one.station_id, name: one.station, href: organisationPath(lang, id, `stations/${one.station_id}`), cells: cellsOf(one) }))}
          />
          <a href={`${path}/export?${query(period)}`} download className={`${linkClass} self-start`}>
            {a.export}
          </a>
        </>
      )}
    </div>
  );
}

type Row = { key: string; name: string; href?: string; cells: string[] };

function Table({ title, columns, rows }: { title: string; columns: string[]; rows: Row[] }) {
  const cell = "px-4 py-3 whitespace-nowrap";
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-lg font-semibold tracking-tight">{title}</h2>
      <div className={`${cardClass} relative overflow-x-auto`} tabIndex={0} role="region" aria-label={title}>
        <table className="w-full text-right tabular-nums">
          <thead className="border-b border-line text-sm text-muted">
            <tr>
              {columns.map((label, i) => (
                <th key={label} scope="col" className={`${cell} font-medium ${i === 0 ? "text-left" : ""}`}>
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {rows.map(({ key, name, href, cells }) => (
              <tr key={key}>
                <th scope="row" className="min-w-40 px-4 py-3 text-left font-normal wrap-anywhere">
                  {href ? (
                    <Link href={href} className={linkClass}>
                      {name}
                    </Link>
                  ) : (
                    name
                  )}
                </th>
                {cells.map((value, i) => (
                  <td key={i} className={`${cell} ${i === 0 ? "font-medium" : ""}`}>
                    {value}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
