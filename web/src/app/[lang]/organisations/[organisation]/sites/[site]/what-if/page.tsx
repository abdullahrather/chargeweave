import type { Metadata } from "next";
import { connection } from "next/server";
import type { ReactNode } from "react";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { WhatIfResult } from "@/lib/api/client";
import { organisationPath } from "@/lib/organisations";
import { pastDays, wholeNumber } from "@/lib/past-days";
import { getSite, getWhatIf } from "@/lib/stations";
import { day as writeDay, energy, euros, percent, price } from "@/lib/units";
import { localeOf } from "../../../../../locale";
import { buttonClass, cardClass, inputClass } from "../../../../../styles";
import { Back } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/sites/[site]/what-if">;

// What the server still knows enough about.
const DAYS = 8;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).whatIf.title };
}

export default async function WhatIfPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const w = t.whatIf;
  const [{ organisation: id, site: siteId }, asked] = await Promise.all([params, searchParams]);
  await connection();
  const days = pastDays(new Date(), DAYS);
  const day = days.find((one) => one === asked.day) ?? days[0];
  const amps = wholeNumber(asked.amps, 6, 10_000);
  const kwh = wholeNumber(asked.kwh, 0, 100_000);
  const kw = wholeNumber(asked.kw, 1, 4_000);
  const [site, found] = await Promise.all([
    getSite(lang, id, siteId),
    getWhatIf(lang, id, siteId, { day, amps, battery_kwh: kwh, battery_kw: kw }),
  ]);
  const most = Math.max(...(found?.results ?? []).map((one) => one.euros), 0);
  const was = found?.results.find((one) => one.way === "was");
  return (
    <div className="flex flex-col gap-8">
      <div className="flex max-w-2xl flex-col gap-3">
        <Back href={organisationPath(lang, id, `sites/${siteId}/circuits`)}>{fill(t.circuits.of, { name: site.name })}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{w.title}</h1>
        <p className="text-muted">{w.intro}</p>
      </div>
      <form className="grid items-end gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Labelled name="day" label={w.day}>
          <select id="day" name="day" defaultValue={day} className={inputClass}>
            {days.map((one) => (
              <option key={one} value={one}>
                {writeDay(lang, `${one}T12:00:00Z`)}
              </option>
            ))}
          </select>
        </Labelled>
        <Labelled name="amps" label={w.amps}>
          <input id="amps" name="amps" type="number" min={6} max={10_000} defaultValue={amps} placeholder={w.asNow} className={inputClass} />
        </Labelled>
        <Labelled name="kwh" label={w.kwh}>
          <input id="kwh" name="kwh" type="number" min={0} max={100_000} defaultValue={kwh} placeholder={w.asNow} className={inputClass} />
        </Labelled>
        <Labelled name="kw" label={w.kw}>
          <input id="kw" name="kw" type="number" min={1} max={4_000} defaultValue={kw} placeholder="50" className={inputClass} />
        </Labelled>
        <button className={buttonClass()}>{w.work}</button>
      </form>
      {found && was ? (
        <section className="flex flex-col gap-4">
          <h2 className="text-lg font-semibold tracking-tight">
            {fill(found.cars === 1 ? w.oneCar : w.cars, { day: writeDay(lang, `${day}T12:00:00Z`), cars: String(found.cars) })}
          </h2>
          <ul className={`${cardClass} divide-y divide-line`}>
            {found.results.map((one) => (
              <li key={one.way} className="flex flex-col gap-2 px-5 py-4">
                <div className="flex flex-wrap items-baseline justify-between gap-x-6">
                  <h3 className="font-medium">{w.ways[one.way]}</h3>
                  <p className="flex items-baseline gap-3 tabular-nums">
                    {one.kwh > 0 && (
                      <span className="text-sm text-muted">
                        {price(lang, perMwh(one))}
                        {perMwh(was) > 0 && change(lang, perMwh(one) / perMwh(was) - 1)}
                      </span>
                    )}
                    <span className="text-lg font-semibold">{euros(lang, one.euros)}</span>
                  </p>
                </div>
                <div aria-hidden className="h-2 rounded-full bg-hover">
                  <div className="h-full rounded-full bg-primary" style={{ width: `${most > 0 ? (Math.max(one.euros, 0) / most) * 100 : 0}%` }} />
                </div>
                <p className="text-sm text-muted">{details(t, lang, one, kwh)}</p>
              </li>
            ))}
          </ul>
          <p className="max-w-2xl text-sm text-muted">
            {w.how}
            {found.left_out > 0 && ` ${fill(w.leftOut, { count: String(found.left_out) })}`}
          </p>
        </section>
      ) : (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">
          {found ? w.nobody : w.noPrices}
          {found && found.left_out > 0 && ` ${fill(w.leftOut, { count: String(found.left_out) })}`}
        </p>
      )}
    </div>
  );
}

function Labelled({ name, label, children }: { name: string; label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={name} className="text-sm font-medium">
        {label}
      </label>
      {children}
    </div>
  );
}

const perMwh = ({ euros, kwh }: WhatIfResult) => (euros / kwh) * 1000;

/** How much more or less that is, if it makes a difference. */
function change(lang: Locale, share: number): string {
  const rounded = Math.round(share * 100);
  return rounded === 0 ? "" : ` (${rounded > 0 ? "+" : "−"}${percent(lang, Math.abs(rounded))})`;
}

function details(t: Dictionary, lang: Locale, one: WhatIfResult, tried?: number): string {
  const w = t.whatIf;
  const parts = [w.about[one.way], fill(w.got, { energy: energy(lang, one.kwh * 1000) })];
  if (one.short > 0) parts.push(fill(w.short, { cars: String(one.short), energy: energy(lang, one.lacked_kwh * 1000) }));
  if (one.battery_kwh > 0) parts.push(fill(w.battery, { energy: energy(lang, one.battery_kwh * 1000) }));
  else if (one.way === "planned" && tried) parts.push(w.unused);
  return parts.join(" ");
}
