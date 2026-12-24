import type { Metadata } from "next";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Price } from "@/lib/api/client";
import { stepsBetween } from "@/lib/curve";
import { cheapestHour, current, days, mean, timeOf } from "@/lib/price-days";
import { listPrices } from "@/lib/prices";
import { price } from "@/lib/units";
import { Live } from "../../../live";
import { localeOf } from "../../../locale";
import { cardClass, linkClass } from "../../../styles";
import { PriceBars } from "../../price-bars";

type Props = PageProps<"/[lang]/organisations/[organisation]/prices">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).prices.title };
}

export default async function PricesPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const p = t.prices;
  const { organisation: id } = await params;
  const prices = await listPrices(lang, id);
  const now = new Date().getTime();
  const { today, tomorrow } = days(prices, now);
  const going = current(today, now);
  const best = cheapestHour(prices, now);
  const cents = prices.map(({ euros_per_mwh }) => euros_per_mwh / 10);
  // The same for both days, so that they can be compared.
  const steps = stepsBetween(Math.min(...cents), Math.max(...cents));
  const isToday = best && today.some(({ starts_at }) => Date.parse(starts_at) === best.starts);
  const numbers: { label: string; value: string; about?: string }[] = [
    ...(going ? [{ label: p.now, value: price(lang, going.euros_per_mwh) }] : []),
    ...(best
      ? [
          {
            label: p.cheapest,
            value: price(lang, best.price),
            about: fill(p.cheapestAt, { day: isToday ? p.today : p.tomorrow, from: timeOf(best.starts), to: timeOf(best.ends) }),
          },
        ]
      : []),
    ...(today.length ? [{ label: p.average, value: price(lang, mean(today)) }] : []),
  ];
  return (
    <div className="flex flex-col gap-8">
      <Live />
      <div className="flex flex-col gap-1">
        <h1 className="text-xl font-semibold tracking-tight">{p.title}</h1>
        <p className="text-muted">{p.text}</p>
      </div>
      {numbers.length > 0 && (
        <dl className="flex flex-wrap gap-x-12 gap-y-5">
          {numbers.map(({ label, value, about }) => (
            <div key={label} className="flex flex-col">
              <dt className="text-sm text-muted">{label}</dt>
              <dd className="text-2xl font-semibold tracking-tight">{value}</dd>
              {about && <dd className="text-sm text-muted">{about}</dd>}
            </div>
          ))}
        </dl>
      )}
      {today.length === 0 && <Empty>{p.none}</Empty>}
      <div className="grid items-start gap-4 lg:grid-cols-2">
        {today.length > 0 && <PriceBars t={t} lang={lang} title={p.today} prices={today} steps={steps} now={going?.starts_at} />}
        {tomorrow.length > 0 ? (
          <PriceBars t={t} lang={lang} title={p.tomorrow} prices={tomorrow} steps={steps} />
        ) : (
          today.length > 0 && <Empty>{p.later}</Empty>
        )}
      </div>
      {prices.length > 0 && <Table t={t} lang={lang} today={today} tomorrow={tomorrow} />}
      <p className="text-sm text-muted">
        {p.source}{" "}
        <a href="https://www.smard.de" className={linkClass}>
          Bundesnetzagentur | SMARD.de
        </a>
        ,{" "}
        <a href={`https://creativecommons.org/licenses/by/4.0/${lang === "de" ? "deed.de" : ""}`} className={linkClass}>
          CC BY 4.0
        </a>
      </p>
    </div>
  );
}

function Empty({ children }: { children: string }) {
  return <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{children}</p>;
}

function Table({ t, lang, today, tomorrow }: { t: Dictionary; lang: Locale; today: Price[]; tomorrow: Price[] }) {
  const p = t.prices;
  const named = [
    { day: p.today, prices: today },
    { day: p.tomorrow, prices: tomorrow },
  ];
  return (
    <details className={`${cardClass} text-sm`}>
      <summary className="cursor-pointer px-5 py-3 font-medium">{fill(p.asTable, { count: String(today.length + tomorrow.length) })}</summary>
      <div className="max-h-96 overflow-auto border-t border-line" tabIndex={0} role="region" aria-label={p.table}>
        <table className="w-full text-right tabular-nums">
          <thead className="text-muted">
            <tr>
              <th scope="col" className="px-5 py-2 text-left font-medium">
                {p.time}
              </th>
              <th scope="col" className="px-5 py-2 font-medium">
                {p.price}
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {named.flatMap(({ day, prices }) =>
              prices.map(({ starts_at, euros_per_mwh }) => (
                <tr key={starts_at}>
                  <td className="px-5 py-2 text-left">
                    {day}, {timeOf(Date.parse(starts_at))}
                  </td>
                  <td className="px-5 py-2">{price(lang, euros_per_mwh)}</td>
                </tr>
              )),
            )}
          </tbody>
        </table>
      </div>
    </details>
  );
}
