import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { listBalances, listRevenue } from "@/lib/ledger";
import { organisationPath } from "@/lib/organisations";
import { todayInGermany } from "@/lib/price-days";
import { sumsOf, type Sums } from "@/lib/revenue";
import { money } from "@/lib/units";
import { localeOf, queryValue } from "../../../locale";
import { buttonClass, cardClass, linkClass } from "../../../styles";
import { Bars } from "../../bars";

type Props = PageProps<"/[lang]/organisations/[organisation]/revenue">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).revenue.title };
}

export default async function RevenuePage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const r = t.revenue;
  const { organisation: id } = await params;
  const asked = await queryValue(searchParams, "year");
  await connection();
  const today = todayInGermany(new Date());
  const thisYear = Number(today.slice(0, 4));
  const year = /^20\d\d$/.test(asked) ? Math.min(Number(asked), thisYear) : thisYear;
  const [rows, balances] = await Promise.all([listRevenue(lang, id, year), listBalances(lang, id)]);
  const all = sumsOf(rows);
  const names: Partial<Record<(typeof balances)[number]["account"], string>> = { drivers: r.owed, provider: r.provider, fees: r.fees, owners: r.owners };
  const left = balances.flatMap(({ account, amount, currency }) => (names[account] ? [{ name: names[account], amount: account === "owners" ? -amount : amount, currency }] : []));
  const path = organisationPath(lang, id, "revenue");
  const month = (i: number, length: "long" | "narrow") => new Intl.DateTimeFormat(lang, { month: length, timeZone: "UTC" }).format(Date.UTC(2027, i));
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="text-xl font-semibold tracking-tight">{r.title}</h1>
          <p className="max-w-2xl text-muted">{r.intro}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link href={`${path}/payments`} className={buttonClass("secondary", "sm")}>
            {t.payments.title}
          </Link>
          <Link href={`${path}/statements`} className={buttonClass("secondary", "sm")}>
            {t.settlements.title}
          </Link>
          <Link href={`${path}/ledger`} className={buttonClass("secondary", "sm")}>
            {r.ledger}
          </Link>
        </div>
      </div>
      <nav aria-label={r.year} className="flex items-center gap-2">
        <Link href={`${path}?year=${year - 1}`} className={buttonClass("secondary", "sm")} aria-label={String(year - 1)}>
          ←
        </Link>
        <span className="px-2 text-lg font-semibold tabular-nums">{year}</span>
        {year < thisYear && (
          <Link href={`${path}?year=${year + 1}`} className={buttonClass("secondary", "sm")} aria-label={String(year + 1)}>
            →
          </Link>
        )}
      </nav>
      {all.length === 0 && (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">
          {fill(r.none, { year: String(year) })}{" "}
          <Link href={organisationPath(lang, id, "price-lists")} className={linkClass}>
            {t.priceLists.title}
          </Link>
        </p>
      )}
      {all.map((sums) => (
        <section key={sums.currency} aria-label={sums.currency} className="flex flex-col gap-6">
          <dl className="flex flex-wrap gap-x-12 gap-y-5">
            {[
              [r.net, money(lang, sums.net, sums.currency)],
              [r.tax, money(lang, sums.tax, sums.currency)],
              [t.sessions.title, new Intl.NumberFormat(lang).format(sums.sessions)],
              ...left.filter(({ currency }) => currency === sums.currency).map(({ name, amount }) => [name, money(lang, amount, sums.currency)]),
            ].map(([label, value]) => (
              <div key={label} className="flex flex-col">
                <dt className="text-sm text-muted">{label}</dt>
                <dd className="text-2xl font-semibold tracking-tight tabular-nums">{value}</dd>
              </div>
            ))}
          </dl>
          <Bars
            lang={lang}
            title={r.byMonth}
            unit={sums.currency}
            first={year === thisYear ? Number(today.slice(5, 7)) - 1 : 11}
            bars={sums.months.map((amount, i) => ({ value: amount / 100, written: money(lang, amount, sums.currency), name: month(i, "long"), tick: month(i, "narrow") }))}
          />
          <Table t={t} lang={lang} organisation={id} sums={sums} />
        </section>
      ))}
      <p className="text-sm text-muted">{r.months}</p>
    </div>
  );
}

function Table({ t, lang, organisation, sums }: { t: Dictionary; lang: Locale; organisation: string; sums: Sums }) {
  const r = t.revenue;
  // Months without any bookings would only take up space.
  const months = sums.months.flatMap((_, i) => (sums.sites.some((site) => site.months[i] !== 0) ? [i] : []));
  const cell = "px-4 py-2.5 whitespace-nowrap";
  const name = (i: number) => new Intl.DateTimeFormat(lang, { month: "short", timeZone: "UTC" }).format(Date.UTC(2027, i));
  return (
    <div className={`${cardClass} relative overflow-x-auto text-sm`} tabIndex={0} role="region" aria-label={r.bySite}>
      <table className="w-full text-right tabular-nums">
        <thead className="border-b border-line text-muted">
          <tr>
            <th scope="col" className={`${cell} text-left font-medium`}>
              {r.site}
            </th>
            {months.map((i) => (
              <th key={i} scope="col" className={`${cell} font-medium`}>
                {name(i)}
              </th>
            ))}
            <th scope="col" className={`${cell} font-medium`}>
              {t.priceLists.total}
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {sums.sites.map((site) => (
            <tr key={site.id}>
              <th scope="row" className="min-w-40 px-4 py-2.5 text-left font-normal wrap-anywhere">
                <Link href={`${organisationPath(lang, organisation, "revenue/ledger")}?q=${encodeURIComponent(site.name)}`} className={linkClass}>
                  {site.name}
                </Link>
              </th>
              {months.map((i) => (
                <td key={i} className={cell}>
                  {site.months[i] === 0 ? "–" : money(lang, site.months[i], sums.currency)}
                </td>
              ))}
              <td className={`${cell} font-medium`}>{money(lang, site.net, sums.currency)}</td>
            </tr>
          ))}
        </tbody>
        <tfoot className="border-t border-line font-semibold">
          <tr>
            <th scope="row" className={`${cell} text-left`}>
              {t.priceLists.total}
            </th>
            {months.map((i) => (
              <td key={i} className={cell}>
                {money(lang, sums.months[i], sums.currency)}
              </td>
            ))}
            <td className={cell}>{money(lang, sums.net, sums.currency)}</td>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}
