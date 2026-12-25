import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { PowerReason } from "@/lib/api/client";
import { powerRange } from "@/lib/units";
import { LocalTime } from "../local-time";
import { cardClass } from "../styles";

/** What a car may take, and what keeps it from getting more. */
export function WhyPower({ t, lang, reasons }: { t: Dictionary; lang: Locale; reasons: PowerReason[] }) {
  const w = t.whyPower;
  const last = reasons.at(-1);
  if (!last) return null;
  const now = last.until ? undefined : last;
  // Newest first.
  const before = reasons.slice(0, now ? -1 : undefined).reverse();
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-lg font-semibold tracking-tight">{w.title}</h2>
      <div className={`${cardClass} text-sm`}>
        {now && (
          <div className="flex flex-col gap-1 px-5 py-4">
            <p className="text-base font-semibold">{amount(t, lang, now)}</p>
            <p>{sentence(t, now)}</p>
            <p className="text-muted">
              {w.since} <LocalTime lang={lang} at={now.since} />
            </p>
          </div>
        )}
        {before.length > 0 && (
          <details open={!now} className={now && "border-t border-line"}>
            <summary className="cursor-pointer px-5 py-3 font-medium">{fill(now ? w.before : w.all, { count: String(before.length) })}</summary>
            <ol className="max-h-96 divide-y divide-line overflow-auto border-t border-line" tabIndex={0} aria-label={w.title}>
              {before.map((reason) => (
                <li key={reason.since} className="flex flex-col gap-0.5 px-5 py-3">
                  <span className="flex flex-wrap justify-between gap-x-6">
                    <span className="font-medium">{amount(t, lang, reason)}</span>
                    <span className="text-muted">
                      <LocalTime lang={lang} at={reason.since} />
                    </span>
                  </span>
                  <span>{sentence(t, reason)}</span>
                </li>
              ))}
            </ol>
          </details>
        )}
      </div>
    </section>
  );
}

function amount(t: Dictionary, lang: Locale, { reason, least_amps: least, most_amps: most, phases }: PowerReason): string {
  if (least === null || most === null) return t.whyPower.unlimited;
  if (most === 0) return t.whyPower.nothing;
  return fill(reason === "gives" ? t.whyPower.givesUpTo : t.whyPower.upTo, { power: powerRange(lang, least * 230 * phases, most * 230 * phases) });
}

function sentence(t: Dictionary, { reason, most_amps, phases, circuit, cars, others, comes_first, first }: PowerReason): string {
  const w = t.whyPower;
  const parts = [reason === "price" && most_amps === 0 ? w.reasons.waits : fill(w.reasons[reason], { circuit: circuit ?? "" })];
  if (reason === "circuit" && cars > 1) parts.push(fill(w.cars, { cars: String(cars) }));
  if (first > 0) parts.push(w.first);
  if (comes_first) parts.push(w.comesFirst);
  if ((reason === "circuit" || reason === "turn") && others > 0) parts.push(fill(w.others, { amps: String(others) }));
  if (phases === 1 && most_amps !== 0) parts.push(w.onePhase);
  return parts.join(" ");
}
