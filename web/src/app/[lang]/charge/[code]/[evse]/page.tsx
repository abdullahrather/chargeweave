import type { Metadata } from "next";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { getGuestPoint } from "@/lib/guests";
import { money } from "@/lib/units";
import { Again } from "../../../again";
import { BackToApp } from "../../../back-to-app";
import { PayButton } from "../../../guest-forms";
import { TONES } from "../../../guest-tones";
import { Branded } from "../../../brand";
import { localeOf } from "../../../locale";
import { PartList } from "../../../organisations/price-parts";
import { State } from "../../../organisations/state";
import { cardClass } from "../../../styles";

type Props = PageProps<"/[lang]/charge/[code]/[evse]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { code, evse } = await params;
  const point = await getGuestPoint(code, evse);
  return { title: { absolute: `${point.site}, ${point.station} · ${point.organisation}` }, robots: { index: false } };
}

/** What the QR code at a charging point leads to. */
export default async function ChargePage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const g = t.guests;
  const { code, evse } = await params;
  const point = await getGuestPoint(code, evse);
  const amount = point.reserve !== null && point.prices ? money(lang, point.reserve, point.prices.currency) : null;
  return (
    <Branded lang={lang} brand={point.brand}>
      <div className="flex animate-enter flex-col gap-6">
        <Again seconds={10} />
        <div className="flex flex-col items-start gap-3">
          <State tone={TONES[point.state]}>{g.states[point.state]}</State>
          <div className="flex flex-col gap-1">
            <h1 className="text-3xl font-semibold tracking-tight text-balance wrap-anywhere">{point.site}</h1>
            <p className="text-muted wrap-anywhere">{point.address}</p>
          </div>
          <p className="font-medium wrap-anywhere">
            {point.station} · {fill(t.stations.point, { number: String(point.evse) })}
          </p>
          <BackToApp t={t} searchParams={searchParams} />
        </div>
        {point.prices && (
          <section aria-labelledby="prices" className={`${cardClass} flex flex-col gap-2 p-5`}>
            <h2 id="prices" className="text-lg font-semibold tracking-tight">
              {g.prices}
            </h2>
            <PartList t={t} lang={lang} prices={point.prices} />
          </section>
        )}
        {amount === null ? (
          <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{g.refused}</p>
        ) : point.state === "free" ? (
          <section aria-labelledby="pay" className="flex flex-col gap-5">
            <h2 id="pay" className="text-lg font-semibold tracking-tight">
              {g.how}
            </h2>
            <ol className="flex flex-col gap-4">
              {[fill(g.stepReserve, { amount }), g.stepPlug, g.stepPay].map((step, i) => (
                <li key={i} className="flex gap-3">
                  <span aria-hidden className="flex size-7 shrink-0 items-center justify-center rounded-full bg-hover text-sm font-semibold tabular-nums">
                    {i + 1}
                  </span>
                  <span className="pt-0.5 text-muted">{step}</span>
                </li>
              ))}
            </ol>
            <PayButton t={t} lang={lang} code={code} evse={point.evse}>
              {fill(g.pay, { amount })}
            </PayButton>
          </section>
        ) : (
          <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{g.wait[point.state]}</p>
        )}
        <p className="text-sm text-muted wrap-anywhere">{fill(g.runBy, { name: point.organisation })}</p>
      </div>
    </Branded>
  );
}
