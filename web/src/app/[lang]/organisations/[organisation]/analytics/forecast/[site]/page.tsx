import type { Metadata } from "next";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { organisationPath } from "@/lib/organisations";
import { getSite } from "@/lib/stations";
import { dayRange, energy, shortDay } from "@/lib/units";
import { getForecast } from "@/lib/usage";
import { localeOf } from "../../../../../locale";
import { Bars } from "../../../../bars";
import { Back } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/analytics/forecast/[site]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).forecast.title };
}

const clock = (hour: number) => `${String(hour).padStart(2, "0")}:00`;

export default async function ForecastPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const f = t.forecast;
  const { organisation: id, site: siteId } = await params;
  const [site, forecast] = await Promise.all([getSite(lang, id, siteId), getForecast(lang, id, siteId)]);
  const { days, method } = forecast;
  const total = days.reduce((sum, { kwh }) => sum + kwh, 0);
  const kwh = (value: number) => energy(lang, value * 1000);
  return (
    <div className="flex flex-col gap-8">
      <div className="flex max-w-2xl flex-col gap-3">
        <Back href={`${organisationPath(lang, id, "analytics")}?site=${site.id}`}>{t.analytics.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{fill(f.of, { name: site.name })}</h1>
        <p className="text-muted">{f.intro}</p>
      </div>
      {!method ? (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{fill(f.tooEarly, { weeks: String(forecast.weeks), needed: String(forecast.weeks_needed) })}</p>
      ) : (
        <>
          <dl className="flex flex-wrap gap-x-12 gap-y-5">
            {[
              [f.total, kwh(total)],
              [f.perHour, kwh(total / (7 * 24))],
              [f.off, `± ${kwh((method === "mean" ? forecast.mean_off_kwh : forecast.last_week_off_kwh) ?? 0)}`],
            ].map(([label, value]) => (
              <div key={label} className="flex flex-col">
                <dt className="text-sm text-muted">{label}</dt>
                <dd className="text-2xl font-semibold tracking-tight">{value}</dd>
              </div>
            ))}
          </dl>
          <div className="grid gap-6 lg:grid-cols-2">
            <Bars
              lang={lang}
              title={f.byDay}
              unit="kWh"
              first={0}
              bars={days.map((one, i) => ({ value: one.kwh, written: kwh(one.kwh), name: dayRange(lang, one.day, one.day), ...(i % 2 === 0 && { tick: shortDay(lang, one.day) }) }))}
            />
            <Bars
              lang={lang}
              title={f.byHour}
              unit="kWh"
              first={0}
              bars={days.flatMap(({ day, hours }, i) =>
                hours.map((value, hour) => ({
                  value,
                  written: kwh(value),
                  name: `${dayRange(lang, day, day)}, ${clock(hour)}–${clock(hour + 1)}`,
                  // In the middle of the day that it names.
                  ...(hour === 12 && i % 2 === 0 && { tick: shortDay(lang, day) }),
                })),
              )}
            />
          </div>
          <section className="flex max-w-2xl flex-col gap-2">
            <h2 className="text-lg font-semibold tracking-tight">{f.how}</h2>
            <p className="text-muted">{f.methods[method]}</p>
            <p className="text-muted">
              {fill(f.tried, { weeks: String(forecast.tried_on_weeks), mean: kwh(forecast.mean_off_kwh ?? 0), last: kwh(forecast.last_week_off_kwh ?? 0) })}
            </p>
            <p className="text-muted">{f.limits}</p>
          </section>
        </>
      )}
    </div>
  );
}
