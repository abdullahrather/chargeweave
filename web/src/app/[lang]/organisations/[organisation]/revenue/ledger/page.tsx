import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { LEDGER_PAGE, listLedger } from "@/lib/ledger";
import { organisationPath } from "@/lib/organisations";
import { todayInGermany } from "@/lib/price-days";
import { lastMonths } from "@/lib/revenue";
import { money, monthOf } from "@/lib/units";
import { LocalTime } from "../../../../local-time";
import { localeOf, queryValue } from "../../../../locale";
import { buttonClass, cardClass, inputClass, linkClass } from "../../../../styles";
import { Back } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/revenue/ledger">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).revenue.ledger };
}

export default async function LedgerPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const r = t.revenue;
  const { organisation: id } = await params;
  const [q, asked, before] = await Promise.all(["q", "month", "before"].map((name) => queryValue(searchParams, name)));
  const month = /^20\d\d-(0[1-9]|1[0-2])$/.test(asked) ? asked : "";
  const booked = await listLedger(lang, id, { q: q.slice(0, 100) || undefined, month: month || undefined, before: before || undefined });
  await connection();
  const months = lastMonths(todayInGermany(new Date()), 24);
  if (month && !months.includes(month)) months.push(month);
  const nameOf = (month: string) => new Intl.DateTimeFormat(lang, { month: "long", year: "numeric", timeZone: "UTC" }).format(Date.parse(`${month}-01`));
  const path = organisationPath(lang, id, "revenue/ledger");
  const page = (last?: string) => {
    const query = new URLSearchParams({ ...(q && { q }), ...(month && { month }), ...(last && { before: last }) });
    return query.size ? `${path}?${query}` : path;
  };
  const cell = "px-5 py-3.5 align-top";
  return (
    <section className="flex flex-col gap-5">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "revenue")}>{r.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{r.ledger}</h1>
        <p className="max-w-2xl text-muted">{r.ledgerText}</p>
      </div>
      <form action={path} className="flex flex-wrap items-end gap-3">
        <label className="flex min-w-0 flex-1 basis-56 flex-col gap-1.5 text-sm font-medium">
          {r.search}
          <input type="search" name="q" defaultValue={q} maxLength={100} className={inputClass} />
        </label>
        <label className="flex basis-48 flex-col gap-1.5 text-sm font-medium">
          {r.month}
          <select name="month" defaultValue={month} className={inputClass}>
            <option value="">{r.anyMonth}</option>
            {months.map((month) => (
              <option key={month} value={month}>
                {nameOf(month)}
              </option>
            ))}
          </select>
        </label>
        <button className={buttonClass("secondary")}>{r.show}</button>
      </form>
      {month && (
        <div className="flex flex-wrap gap-x-6 gap-y-2">
          <a href={`${path}/export?month=${month}`} download className={linkClass}>
            {fill(r.export, { month: nameOf(month) })}
          </a>
          <a href={`${path}/export?month=${month}&lines=accounts`} download className={linkClass}>
            {r.journal}
          </a>
        </div>
      )}
      {booked.length > 0 ? (
        <div className={`${cardClass} overflow-hidden`}>
          <table className="w-full text-left">
            <thead className="border-b border-line text-sm text-muted">
              <tr>
                <th scope="col" className="px-5 py-2.5 font-medium">{r.what}</th>
                <th scope="col" className="px-5 py-2.5 font-medium max-sm:hidden">{r.booked}</th>
                <th scope="col" className="px-5 py-2.5 text-right font-medium">{r.amount}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {booked.map((one) => (
                <tr key={one.id}>
                  <td className={`${cell} wrap-anywhere`}>
                    {one.takes_back ? r.takesBack : { session: r.charged, payment: r.paid, refund: r.refunded, settlement: r.settled }[one.kind]}{" "}
                    {one.session_id ? (
                      <Link href={organisationPath(lang, id, `sessions/${one.session_id}`)} className={linkClass}>
                        <LocalTime lang={lang} at={one.charged_at} />
                      </Link>
                    ) : one.kind === "settlement" ? (
                      monthOf(lang, one.charged_at)
                    ) : (
                      <LocalTime lang={lang} at={one.charged_at} />
                    )}
                    <span className="block text-sm text-muted">
                      {[one.site, one.station].filter(Boolean).join(" · ")}
                    </span>
                    {one.taken_back && <span className="block text-sm text-muted">{r.takenBack}</span>}
                  </td>
                  <td className={`${cell} text-sm text-muted max-sm:hidden`}>
                    <LocalTime lang={lang} at={one.booked_at} />
                  </td>
                  <td className={`${cell} text-right tabular-nums`}>
                    <span className={one.taken_back ? "text-muted line-through" : "font-medium"}>{money(lang, one.kind === "settlement" ? one.share : one.total, one.currency)}</span>
                    {one.kind === "session" && (
                      <span className="block text-sm text-muted">{fill(r.split, { net: money(lang, one.revenue, one.currency), tax: money(lang, one.tax, one.currency) })}</span>
                    )}
                    {one.fee > 0 && <span className="block text-sm text-muted">{fill(r.fee, { fee: money(lang, one.fee, one.currency) })}</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{before ? r.end : r.nothing}</p>
      )}
      <div className="flex flex-wrap gap-3">
        {before && (
          <Link href={page()} className={buttonClass("secondary", "sm")}>
            {t.sessions.newest}
          </Link>
        )}
        {booked.length === LEDGER_PAGE && (
          <Link href={page(booked[booked.length - 1].id)} className={buttonClass("secondary", "sm")}>
            {r.older}
          </Link>
        )}
      </div>
    </section>
  );
}
