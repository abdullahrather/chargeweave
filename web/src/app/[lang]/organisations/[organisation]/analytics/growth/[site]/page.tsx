import type { Metadata } from "next";
import type { ReactNode } from "react";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { organisationPath } from "@/lib/organisations";
import { wholeNumber } from "@/lib/past-days";
import { getSite } from "@/lib/stations";
import { energy, kilowatts } from "@/lib/units";
import { getGrowth } from "@/lib/usage";
import { localeOf } from "../../../../../locale";
import { buttonClass, cardClass, inputClass } from "../../../../../styles";
import { Back } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/analytics/growth/[site]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).growth.title };
}

export default async function GrowthPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const g = t.growth;
  const [{ organisation: id, site: siteId }, asked] = await Promise.all([params, searchParams]);
  const growth = wholeNumber(asked.growth, 0, 400) ?? 50;
  const patience = wholeNumber(asked.patience, 0, 240) ?? 15;
  const points = wholeNumber(asked.points, 1, 1000);
  const [site, plan] = await Promise.all([getSite(lang, id, siteId), getGrowth(lang, id, siteId, { growth, patience, points })]);
  const number = (value: number) => new Intl.NumberFormat(lang, { maximumFractionDigits: 1 }).format(value);
  const share = (value: number) => new Intl.NumberFormat(lang, { style: "percent", maximumFractionDigits: 1 }).format(value / 100);
  const minutes = (value: number) => `${number(Math.round(value))}\u00a0min`;
  return (
    <div className="flex flex-col gap-8">
      <div className="flex max-w-2xl flex-col gap-3">
        <Back href={`${organisationPath(lang, id, "analytics")}?site=${site.id}`}>{t.analytics.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{fill(g.of, { name: site.name })}</h1>
        <p className="text-muted">{g.intro}</p>
      </div>
      <form className="grid items-end gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { name: "growth", label: g.more, value: growth, min: 0, max: 400 },
          { name: "patience", label: g.patience, value: patience, min: 0, max: 240 },
          { name: "points", label: g.points, value: points, min: 1, max: 1000, placeholder: plan.points_needed ? fill(g.asNeeded, { count: String(plan.points_needed) }) : undefined },
        ].map(({ name, label, value, ...props }) => (
          <label key={name} className="flex flex-col gap-1.5 text-sm font-medium">
            {label}
            <input type="number" name={name} defaultValue={value} className={inputClass} {...props} />
          </label>
        ))}
        <button className={buttonClass()}>{g.work}</button>
      </form>
      {plan.points_needed == null || plan.points == null ? (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{fill(g.tooEarly, { days: String(plan.days), needed: String(plan.days_needed) })}</p>
      ) : (
        <>
          <dl className="flex flex-wrap gap-x-12 gap-y-5">
            {[
              { label: g.cars, value: number(plan.cars_then), detail: fill(g.now, { value: number(plan.cars) }) },
              { label: g.pointsNeeded, value: number(plan.points_needed), detail: fill(g.now, { value: number(plan.points_now) }) },
              { label: g.connection, value: plan.amps_needed == null ? g.beyond : `${number(plan.amps_needed)}\u00a0A`, detail: fill(g.peak, { power: kilowatts(lang, plan.peak_kw ?? 0) }) },
            ].map(({ label, value, detail }) => (
              <div key={label} className="flex flex-col">
                <dt className="text-sm text-muted">{label}</dt>
                <dd className="text-2xl font-semibold tracking-tight">{value}</dd>
                <dd className="text-sm text-muted">{detail}</dd>
              </div>
            ))}
          </dl>
          <div className="grid items-start gap-8 lg:grid-cols-2">
            <Options
              title={g.byPoints}
              columns={[g.points, g.turnedAway, g.waited, g.wait]}
              rows={plan.points_options.map((one) => ({
                name: number(one.points),
                chosen: one.points === plan.points_needed && g.enough,
                cells: [share(one.turned_away_percent), share(one.waited_percent), one.waited_percent > 0 ? minutes(one.mean_wait_minutes) : "–"],
              }))}
            />
            <Options
              title={fill(plan.points === 1 ? g.byConnectionOne : g.byConnection, { points: number(plan.points) })}
              columns={[g.fuse, g.power, g.short, g.lacked]}
              rows={plan.connections.map((one) => ({
                name: `${number(one.amps)}\u00a0A`,
                chosen: one.amps === plan.amps_needed && g.enough,
                cells: [kilowatts(lang, one.kw), share(one.short_percent), energy(lang, one.lacked_kwh * 1000)],
              }))}
            />
          </div>
          <section className="flex max-w-2xl flex-col gap-2">
            <h2 className="text-lg font-semibold tracking-tight">{g.how}</h2>
            <p className="text-muted">{fill(g.howText, { days: String(plan.days) })}</p>
            <p className="text-muted">{g.limits}</p>
          </section>
        </>
      )}
    </div>
  );
}

function Options({ title, columns, rows }: { title: string; columns: string[]; rows: { name: string; chosen: ReactNode; cells: string[] }[] }) {
  return (
    <section className="flex min-w-0 flex-col gap-3">
      <h2 className="text-lg font-semibold tracking-tight">{title}</h2>
      <div className={`${cardClass} relative overflow-x-auto`} tabIndex={0} role="region" aria-label={title}>
        <table className="w-full text-right tabular-nums">
          <thead className="border-b border-line text-sm text-muted">
            <tr>
              {columns.map((label, i) => (
                <th key={label} scope="col" className={`px-2.5 py-3 sm:px-4 align-bottom font-medium ${i === 0 ? "text-left" : ""}`}>
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {rows.map(({ name, chosen, cells }) => (
              <tr key={name} className={chosen ? "bg-hover" : undefined}>
                <th scope="row" className={`px-2.5 py-3 sm:px-4 text-left whitespace-nowrap ${chosen ? "font-semibold" : "font-normal"}`}>
                  {name}
                  {chosen && <span className="block text-sm font-normal text-muted">{chosen}</span>}
                </th>
                {cells.map((value, i) => (
                  <td key={i} className="px-2.5 py-3 sm:px-4 whitespace-nowrap">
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
