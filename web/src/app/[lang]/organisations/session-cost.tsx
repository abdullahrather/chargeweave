import Link from "next/link";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Cost, SessionCosts } from "@/lib/api/client";
import { organisationPath } from "@/lib/organisations";
import { money, quantity, unitPrice } from "@/lib/units";
import { LocalTime } from "../local-time";
import { cardClass, linkClass } from "../styles";
import { State } from "./station-parts";

/** What a session costs, and which part of it each line comes from. Nothing if no prices count. */
export function SessionCost({ t, lang, organisation, costs }: { t: Dictionary; lang: Locale; organisation: string; costs: SessionCosts }) {
  const c = t.costs;
  const [newest, ...older] = costs.results;
  const cost = newest ?? costs.so_far;
  if (!cost || !costs.price_list) return null;
  return (
    <section aria-labelledby="cost" className={`${cardClass} flex flex-col gap-4 p-5`}>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <h2 id="cost" className="text-lg font-semibold tracking-tight">
          {c.title}
        </h2>
        {!newest && <State tone="active">{c.soFar}</State>}
        <span className="text-sm text-muted sm:ml-auto">
          {c.by}{" "}
          <Link href={organisationPath(lang, organisation, `price-lists/${costs.price_list.id}`)} className={linkClass}>
            {costs.price_list.name}
          </Link>
        </span>
      </div>
      <Bill t={t} lang={lang} cost={cost} freeMinutes={(newest?.prices ?? costs.prices)?.idle_free_minutes ?? 0} />
      {older.length > 0 && (
        <details className="border-t border-line pt-3 text-sm">
          <summary className="cursor-pointer font-medium">{fill(c.older, { count: String(older.length) })}</summary>
          <p className="mt-2 text-muted">{c.olderText}</p>
          <ul className="mt-2 flex flex-col gap-1">
            {older.map((result) => (
              <li key={result.worked_out_at} className="flex justify-between gap-4 tabular-nums">
                <LocalTime lang={lang} at={result.worked_out_at} seconds />
                <span>{money(lang, result.total, result.currency)}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}

export function Bill({ t, lang, cost, freeMinutes }: { t: Dictionary; lang: Locale; cost: Cost; freeMinutes: number }) {
  const p = t.priceLists;
  return (
    <div>
      <ul className="divide-y divide-line">
        {cost.lines.map(({ part, kind, price, quantity: amount, amount: hundredths, spans }) => (
          <li key={part} className="flex flex-col gap-1 py-3 first:pt-0">
            <div className="flex flex-wrap items-baseline justify-between gap-x-6">
              <span>
                {p.kinds[kind]}
                {kind !== "start" && (
                  <span className="text-muted tabular-nums">
                    {" · "}
                    {quantity(lang, amount, p.units[kind])} × {unitPrice(lang, price, cost.currency)}
                  </span>
                )}
              </span>
              <span className="ml-auto font-medium tabular-nums">{money(lang, hundredths, cost.currency)}</span>
            </div>
            {kind !== "start" && (
              <ul className="flex flex-col gap-0.5 text-sm text-muted">
                {kind === "idle" && freeMinutes > 0 && <li>{fill(p.freeIdle, { minutes: String(freeMinutes) })}</li>}
                {spans.map(({ begins, ends, quantity: share }) => (
                  <li key={begins} className="tabular-nums">
                    <LocalTime lang={lang} at={begins} /> – <LocalTime lang={lang} at={ends} />
                    {spans.length > 1 && `: ${quantity(lang, share, p.units[kind])}`}
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
      <div className="flex items-baseline justify-between gap-4 border-t border-line pt-3 font-semibold">
        <span>{p.total}</span>
        <span className="text-2xl tracking-tight tabular-nums">{money(lang, cost.total, cost.currency)}</span>
      </div>
      <p className="text-right text-sm text-muted">{fill(p.ofThat, { tax: money(lang, cost.tax, cost.currency) })}</p>
    </div>
  );
}
