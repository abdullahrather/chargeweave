import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Usage } from "@/lib/api/client";
import { organisationPath } from "@/lib/organisations";
import { todayInGermany } from "@/lib/price-days";
import { listSites } from "@/lib/stations";
import { dayRange, energy, shortDay, spent } from "@/lib/units";
import { getUsage } from "@/lib/usage";
import { change, chosenPeriod, daysIn, daysLater, endsOf, ticksOf } from "@/lib/usage-days";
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
  const barsOf = (value: (usage: Usage) => number, write: (usage: Usage) => string) =>
    usage.periods.map((one, i) => ({
      value: value(one),
      written: write(one),
      name: dayRange(lang, one.begins_on, ends[i]),
      ...(ticks[i] && { tick: period.step === "month" ? month.format(Date.parse(one.begins_on)) : shortDay(lang, one.begins_on) }),
    }));

  const { total, before } = usage;
  const back = total.returned_wh > 0 || before.returned_wh > 0;
  const figures = [
    { label: a.energy, value: energy(lang, total.energy_wh), change: change(lang, total.energy_wh, before.energy_wh) },
    { label: t.sessions.title, value: count.format(total.sessions), change: change(lang, total.sessions, before.sessions) },
    { label: a.connected, value: spent(total.connected_seconds), change: change(lang, total.connected_seconds, before.connected_seconds) },
    ...(back ? [{ label: t.sessions.returned, value: energy(lang, total.returned_wh), change: change(lang, total.returned_wh, before.returned_wh) }] : []),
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
      <dl className="flex flex-wrap gap-x-12 gap-y-5">
        {figures.map(({ label, value, change }) => (
          <div key={label} className="flex flex-col">
            <dt className="text-sm text-muted">{label}</dt>
            <dd className="text-2xl font-semibold tracking-tight">{value}</dd>
            {change && <dd className="text-sm text-muted">{fill(days === 1 ? a.changeOneDay : a.change, { change, count: String(days) })}</dd>}
          </div>
        ))}
      </dl>
      {total.sessions === 0 ? (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{a.none}</p>
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Bars lang={lang} title={a.energy} unit="kWh" first={usage.periods.length - 1} bars={barsOf((one) => one.energy_wh / 1000, (one) => energy(lang, one.energy_wh))} />
          <Bars lang={lang} title={t.sessions.title} first={usage.periods.length - 1} least={4} bars={barsOf((one) => one.sessions, (one) => count.format(one.sessions))} />
        </div>
      )}
      {usage.hours.some(({ cars }) => cars > 0) && <BusyHours t={t} lang={lang} hours={usage.hours} />}
      {total.sessions > 0 && (
        <>
          {!site && (
            <UsageTable t={t} lang={lang} title={a.bySite} name={a.site} back={back} rows={usage.sites.map((one) => ({ ...one, name: one.site, href: organisationPath(lang, id, `sites/${one.site_id}`) }))} />
          )}
          <UsageTable
            t={t}
            lang={lang}
            title={a.topStations}
            name={a.station}
            back={back}
            rows={usage.stations.map((one) => ({ ...one, name: one.station, href: organisationPath(lang, id, `stations/${one.station_id}`) }))}
          />
          <a href={`${path}/export?${query(period)}`} download className={`${linkClass} self-start`}>
            {a.export}
          </a>
        </>
      )}
    </div>
  );
}

function UsageTable({ t, lang, title, name, back, rows }: { t: Dictionary; lang: Locale; title: string; name: string; back: boolean; rows: (Usage & { name: string; href: string })[] }) {
  const cell = "px-4 py-3 whitespace-nowrap";
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-lg font-semibold tracking-tight">{title}</h2>
      <div className={`${cardClass} relative overflow-x-auto`} tabIndex={0} role="region" aria-label={title}>
        <table className="w-full text-right tabular-nums">
          <thead className="border-b border-line text-sm text-muted">
            <tr>
              <th scope="col" className={`${cell} text-left font-medium`}>
                {name}
              </th>
              {[t.analytics.energy, t.sessions.title, t.analytics.connected, ...(back ? [t.sessions.returned] : [])].map((label) => (
                <th key={label} scope="col" className={`${cell} font-medium`}>
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {rows.map((row) => (
              <tr key={row.href}>
                <th scope="row" className="min-w-40 px-4 py-3 text-left font-normal wrap-anywhere">
                  <Link href={row.href} className={linkClass}>
                    {row.name}
                  </Link>
                </th>
                <td className={`${cell} font-medium`}>{energy(lang, row.energy_wh)}</td>
                <td className={cell}>{new Intl.NumberFormat(lang).format(row.sessions)}</td>
                <td className={cell}>{spent(row.connected_seconds)}</td>
                {back && <td className={cell}>{energy(lang, row.returned_wh)}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
