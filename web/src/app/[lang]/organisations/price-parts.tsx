import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Prices } from "@/lib/api/client";
import { describeTimes } from "@/lib/price-drafts";
import { unitPrice } from "@/lib/units";

/** Prices as people read them, in the order in which they count. */
export function PartList({ t, lang, prices }: { t: Dictionary; lang: Locale; prices: Prices }) {
  const p = t.priceLists;
  if (prices.parts.length === 0) return <p className="text-muted">{p.free}</p>;
  return (
    <div className="flex flex-col gap-2">
      <ul className="divide-y divide-line">
        {prices.parts.map(({ kind, price, times }, number) => (
          <li key={number} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-0.5 py-2">
            <span>
              {p.kinds[kind]}
              <span className="block text-sm text-muted empty:hidden">{describeTimes(lang, times)}</span>
            </span>
            <span className="font-semibold tabular-nums">
              {unitPrice(lang, Number(price), prices.currency)}
              <span className="font-normal text-muted">{p.per[kind]}</span>
            </span>
          </li>
        ))}
      </ul>
      <p className="text-sm text-muted">
        {fill(p.taxIn, { percent: String(Number(prices.tax_percent)) })}
        {prices.idle_free_minutes ? ` ${fill(p.freeIdle, { minutes: String(prices.idle_free_minutes) })}` : ""}
      </p>
    </div>
  );
}
