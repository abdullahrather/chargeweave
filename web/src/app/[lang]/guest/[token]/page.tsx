import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { getGuestPayment } from "@/lib/guests";
import type { Tone } from "@/lib/station-state";
import { duration, energy, money, percent, power } from "@/lib/units";
import { Again } from "../../again";
import { BackToApp } from "../../back-to-app";
import { EmailForm, StopButton } from "../../guest-forms";
import { LocalTime } from "../../local-time";
import { Branded } from "../../brand";
import { localeOf } from "../../locale";
import { InvoiceLinks } from "../../organisations/invoice-links";
import { Bill } from "../../organisations/session-cost";
import { State } from "../../organisations/state";
import { buttonClass, cardClass } from "../../styles";

type Props = PageProps<"/[lang]/guest/[token]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  // Whoever has the address can stop the car from charging, so nobody else gets to know it.
  const { brand } = await getGuestPayment((await params).token);
  return { title: { absolute: `${getDictionary(await localeOf(params)).guests.title} · ${brand.name}` }, robots: { index: false }, referrer: "no-referrer" };
}

const TONES: Record<string, Tone> = { charging: "active", starting: "busy", stopping: "busy", settling: "busy", paid: "free", not_charged: "free" };

/** What a guest sees from paying until the car is unplugged. */
export default async function GuestPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const g = t.guests;
  const { token } = await params;
  const payment = await getGuestPayment(token);
  const { step, session, currency, reserved } = payment;
  const goesOn = ["paying", "starting", "charging", "stopping", "settling"].includes(step);
  const paid = payment.captured - payment.refunded;
  const cost = session?.cost ?? null;
  const used = cost ? Math.min(100, (cost.total / reserved) * 100) : 0;
  return (
    <Branded lang={lang} brand={payment.brand}>
      <div className="flex animate-enter flex-col gap-6">
        {/* A receipt may still get cheaper, but nobody has to wait for that. */}
        {goesOn && <Again seconds={step === "charging" ? 5 : 2} />}
        <div className="flex flex-col items-start gap-3">
          <State tone={TONES[step] ?? "off"}>{g.steps[step]}</State>
          <h1 className="text-3xl font-semibold tracking-tight text-balance">{g.headlines[step]}</h1>
          <p className="text-muted wrap-anywhere">
            {payment.site} · {payment.station} · {fill(t.stations.point, { number: String(payment.evse) })}
          </p>
          <p role="status" className="empty:hidden">
            {fill(g.texts[step], { amount: money(lang, step === "paid" ? reserved - payment.captured : reserved, currency) })}
          </p>
          <BackToApp t={t} searchParams={searchParams} />
        </div>
        {step === "starting" && payment.plug_in_until && (
          <div className={`${cardClass} flex items-center gap-5 p-5`}>
            <span aria-hidden className="flex size-16 shrink-0 items-center justify-center rounded-full bg-primary text-on-primary">
              <svg viewBox="0 0 24 24" className="size-8" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4" />
              </svg>
            </span>
            <p className="flex flex-col">
              <span className="text-sm text-muted">{g.waits}</span>
              <span className="text-2xl font-semibold tracking-tight tabular-nums">
                <LocalTime lang={lang} at={payment.plug_in_until} clock />
              </span>
            </p>
          </div>
        )}
        {session && (step === "charging" || step === "stopping" || step === "settling") && (
          <section aria-label={g.live} className={`${cardClass} flex flex-col gap-5 p-5`}>
            <div className="flex items-end justify-between gap-4">
              <p className="flex flex-col">
                <span className="text-sm text-muted">{t.sessions.energy}</span>
                <span className="text-4xl font-semibold tracking-tight tabular-nums">{energy(lang, session.kwh * 1000)}</span>
              </p>
              {cost && (
                <p className="flex flex-col text-right">
                  <span className="text-sm text-muted">{t.costs.soFar}</span>
                  <span className="text-2xl font-semibold tracking-tight tabular-nums">{money(lang, cost.total, currency)}</span>
                </p>
              )}
            </div>
            {cost && (
              <div className="flex flex-col gap-1.5">
                <div role="meter" aria-label={g.used} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(used)} className="h-2 overflow-hidden rounded-full bg-hover">
                  <div className="h-full rounded-full bg-(--meter,var(--primary)) transition-[width] duration-700" style={{ width: `${used}%` }} />
                </div>
                <p className="text-sm text-muted">{fill(g.ofReserved, { amount: money(lang, reserved, currency) })}</p>
              </div>
            )}
            <dl className="grid grid-cols-3 gap-3 text-sm">
              {session.power_w !== null && <Fact label={t.sessions.power}>{power(lang, session.power_w)}</Fact>}
              {session.soc !== null && <Fact label={g.battery}>{percent(lang, session.soc)}</Fact>}
              <Fact label={g.since}>
                <LocalTime lang={lang} at={session.started_at} clock />
              </Fact>
            </dl>
          </section>
        )}
        {session && cost && (step === "paid" || step === "not_charged") && (
          <section aria-labelledby="receipt" className={`${cardClass} flex flex-col gap-4 p-5`}>
            <div className="flex flex-col gap-0.5">
              <h2 id="receipt" className="text-lg font-semibold tracking-tight">
                {g.receipt}
              </h2>
              <p className="text-sm text-muted tabular-nums">
                <LocalTime lang={lang} at={session.started_at} /> · {energy(lang, session.kwh * 1000)}
                {session.ended_at && ` · ${duration(session.started_at, session.ended_at)}`}
              </p>
            </div>
            <Bill t={t} lang={lang} cost={cost} freeMinutes={0} />
            {step === "paid" && (
              <div className="flex items-baseline justify-between gap-4 rounded-lg bg-success-soft px-4 py-3 text-success">
                <span>{g.paidByCard}</span>
                <span className="font-semibold tabular-nums">{money(lang, paid, currency)}</span>
              </div>
            )}
            {payment.refunded > 0 && <p className="text-sm text-muted">{fill(g.refunded, { amount: money(lang, payment.refunded, currency) })}</p>}
          </section>
        )}
        {payment.invoices.length > 0 && (
          <section aria-labelledby="invoice" className={`${cardClass} flex flex-col gap-4 p-5`}>
            <h2 id="invoice" className="text-lg font-semibold tracking-tight">
              {t.invoices.title}
            </h2>
            <div className="flex flex-col items-start gap-2">
              <InvoiceLinks t={t} path={`/${lang}/guest/${token}/invoices`} invoices={payment.invoices} />
            </div>
            <EmailForm t={t} lang={lang} token={token} />
          </section>
        )}
        <div className="flex flex-wrap gap-3 empty:hidden">
          {(step === "charging" || step === "starting") && <StopButton t={t} lang={lang} token={token} begun={step === "charging"} />}
          {(step === "expired" || step === "not_charged") && payment.code && (
            <Link href={`/${lang}/charge/${payment.code}/${payment.evse}`} className={buttonClass()}>
              {g.again}
            </Link>
          )}
        </div>
        <p className="text-sm text-muted">{goesOn ? g.keep : g.keepReceipt}</p>
      </div>
    </Branded>
  );
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col">
      <dt className="text-muted">{label}</dt>
      <dd className="font-medium tabular-nums">{children}</dd>
    </div>
  );
}
