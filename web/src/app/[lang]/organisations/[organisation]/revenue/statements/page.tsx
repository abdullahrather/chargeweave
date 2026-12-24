import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { LEDGER_PAGE, listStatements } from "@/lib/ledger";
import { organisationPath } from "@/lib/organisations";
import { money, monthName, quantity } from "@/lib/units";
import { localeOf, queryValue } from "../../../../locale";
import { buttonClass, cardClass, linkClass } from "../../../../styles";
import { Back } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/revenue/statements">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).settlements.title };
}

export default async function StatementsPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const s = t.settlements;
  const { organisation: id } = await params;
  const before = await queryValue(searchParams, "before");
  const statements = await listStatements(lang, id, { before: before || undefined });
  const path = organisationPath(lang, id, "revenue/statements");
  return (
    <section className="flex flex-col gap-5">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "revenue")}>{t.revenue.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{s.title}</h1>
        <p className="max-w-2xl text-muted">{s.text}</p>
      </div>
      {statements.length > 0 ? (
        <ul className={`${cardClass} divide-y divide-line`}>
          {statements.map((one) => (
            <li key={one.id} className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2 px-5 py-3.5">
              <div className="flex min-w-0 flex-col gap-1 wrap-anywhere">
                <span className="font-medium">
                  {monthName(lang, one.month)} · {one.site}
                </span>
                <span className="text-sm text-muted">{one.owner}</span>
                <a href={`${path}/${one.id}`} download className={`${linkClass} self-start text-sm`}>
                  {s.file}
                </a>
              </div>
              <div className="ml-auto flex flex-col items-end gap-1 text-right tabular-nums">
                <span className="font-medium">{money(lang, one.amount, one.currency)}</span>
                <span className="text-sm text-muted">{fill(s.of, { revenue: money(lang, one.revenue, one.currency), kwh: quantity(lang, one.kwh, "kWh") })}</span>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{before ? s.end : s.none}</p>
      )}
      <div className="flex flex-wrap gap-3">
        {before && (
          <Link href={path} className={buttonClass("secondary", "sm")}>
            {t.sessions.newest}
          </Link>
        )}
        {statements.length === LEDGER_PAGE && (
          <Link href={`${path}?before=${statements[statements.length - 1].id}`} className={buttonClass("secondary", "sm")}>
            {s.older}
          </Link>
        )}
      </div>
    </section>
  );
}
