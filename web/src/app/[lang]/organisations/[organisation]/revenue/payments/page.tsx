import type { Metadata } from "next";
import Link from "next/link";
import { type Dictionary, fill, getDictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { components } from "@/lib/api/schema";
import { LEDGER_PAGE, listPayments, reconcile } from "@/lib/ledger";
import { organisationPath } from "@/lib/organisations";
import type { Tone } from "@/lib/station-state";
import { money } from "@/lib/units";
import { LocalTime } from "../../../../local-time";
import { localeOf, queryValue } from "../../../../locale";
import { buttonClass, cardClass, linkClass } from "../../../../styles";
import { InvoiceLinks } from "../../../invoice-links";
import { Back, State } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/revenue/payments">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).payments.title };
}

const TONES: Record<string, Tone> = { open: "busy", reserved: "active", captured: "free", failed: "danger" };

export default async function PaymentsPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const p = t.payments;
  const { organisation: id } = await params;
  const before = await queryValue(searchParams, "before");
  const [payments, comparison] = await Promise.all([listPayments(lang, id, { before: before || undefined }), before ? undefined : reconcile(lang, id)]);
  const path = organisationPath(lang, id, "revenue/payments");
  return (
    <section className="flex flex-col gap-5">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "revenue")}>{t.revenue.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{p.title}</h1>
        <p className="max-w-2xl text-muted">{p.text}</p>
      </div>
      {comparison && comparison.payments > 0 && <Comparison lang={lang} t={t} organisation={id} found={comparison} />}
      {payments.length > 0 ? (
        <ul className={`${cardClass} divide-y divide-line`}>
          {payments.map((one) => (
            <li key={one.id} className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2 px-5 py-3.5">
              <div className="flex min-w-0 flex-col gap-1 wrap-anywhere">
                {one.session_id ? (
                  <Link href={organisationPath(lang, id, `sessions/${one.session_id}`)} className={`${linkClass} self-start`}>
                    <LocalTime lang={lang} at={one.created_at} />
                  </Link>
                ) : (
                  <LocalTime lang={lang} at={one.created_at} />
                )}
                <span className="text-sm text-muted">
                  {one.site} · {one.station} · {fill(t.stations.point, { number: String(one.evse) })}
                </span>
                {one.invoices.length > 0 && (
                  <span className="flex flex-wrap gap-x-4 gap-y-1">
                    <InvoiceLinks t={t} path={organisationPath(lang, id, "revenue/invoices")} invoices={one.invoices} />
                  </span>
                )}
                {one.problem && <span className="text-sm text-danger">{one.problem}</span>}
              </div>
              <div className="ml-auto flex flex-col items-end gap-1 text-right">
                <State tone={TONES[one.state] ?? "off"}>{p.states[one.state]}</State>
                <span className="tabular-nums">
                  {one.state === "captured" && <span className="font-medium">{money(lang, one.captured - one.refunded, one.currency)} </span>}
                  <span className="text-sm text-muted">{one.state === "captured" ? fill(p.reserved, { amount: money(lang, one.reserved, one.currency) }) : money(lang, one.reserved, one.currency)}</span>
                </span>
                {one.refunded > 0 && <span className="text-sm text-muted">{fill(p.refunded, { amount: money(lang, one.refunded, one.currency) })}</span>}
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{before ? p.end : p.none}</p>
      )}
      <div className="flex flex-wrap gap-3">
        {before && (
          <Link href={path} className={buttonClass("secondary", "sm")}>
            {t.sessions.newest}
          </Link>
        )}
        {payments.length === LEDGER_PAGE && (
          <Link href={`${path}?before=${payments[payments.length - 1].id}`} className={buttonClass("secondary", "sm")}>
            {p.older}
          </Link>
        )}
      </div>
    </section>
  );
}

function Comparison({ lang, t, organisation, found }: { lang: Locale; t: Dictionary; organisation: string; found: components["schemas"]["Reconciliation"] }) {
  const p = t.payments;
  const differs = found.differing > 0;
  return (
    <section aria-labelledby="comparison" className={`${cardClass} flex flex-col gap-4 px-5 py-4`}>
      <div className="flex flex-col gap-1.5">
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1">
          <h2 id="comparison" className="font-semibold">
            {p.check}
          </h2>
          <State tone={differs ? "danger" : "free"}>{differs ? fill(p.differing, { count: new Intl.NumberFormat(lang).format(found.differing) }) : p.agreeing}</State>
        </div>
        <p className="max-w-2xl text-sm">{differs ? p.differ : p.agree}</p>
        <p className="text-sm text-muted">
          {fill(p.until, { count: new Intl.NumberFormat(lang).format(found.payments) })} <LocalTime lang={lang} at={found.read_until} />
        </p>
      </div>
      <dl className="flex flex-col gap-1.5 text-sm tabular-nums">
        {found.sums.map((one) => (
          <div key={one.currency} className="flex flex-wrap gap-x-8 gap-y-1">
            <Amount name={p.provider} amount={money(lang, one.provider, one.currency)} />
            <Amount name={p.ledger} amount={money(lang, one.ledger, one.currency)} />
          </div>
        ))}
      </dl>
      {differs && (
        <ul className="divide-y divide-line border-t border-line">
          {found.differences.map((one) => (
            <li key={one.payment_id} className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2 py-3 last:pb-0">
              <div className="flex min-w-0 flex-col gap-1 wrap-anywhere">
                {one.session_id ? (
                  <Link href={organisationPath(lang, organisation, `sessions/${one.session_id}`)} className={`${linkClass} self-start`}>
                    <LocalTime lang={lang} at={one.created_at} />
                  </Link>
                ) : (
                  <LocalTime lang={lang} at={one.created_at} />
                )}
                <span className="text-sm text-muted">
                  {one.site} · {one.station}
                </span>
                <span className="text-sm">{fill(p.last, { what: p.kinds[one.last ?? "none"] ?? one.last })}</span>
              </div>
              <dl className="ml-auto flex flex-col gap-1 text-sm tabular-nums">
                <Amount name={p.provider} amount={money(lang, one.provider, one.currency)} />
                <Amount name={p.ledger} amount={money(lang, one.ledger, one.currency)} />
              </dl>
            </li>
          ))}
        </ul>
      )}
      {found.differing > found.differences.length && <p className="text-sm text-muted">{fill(p.more, { shown: String(found.differences.length), all: String(found.differing) })}</p>}
    </section>
  );
}

function Amount({ name, amount }: { name: string; amount: string }) {
  return (
    <div className="flex justify-between gap-3">
      <dt className="text-muted">{name}</dt>
      <dd className="font-medium">{amount}</dd>
    </div>
  );
}
