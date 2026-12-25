import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { getGuestSite } from "@/lib/guests";
import { samePrices } from "@/lib/guest-map";
import { kilowatts, money } from "@/lib/units";
import { Again } from "../../../again";
import { BrandMark } from "../../../brand";
import { TONES } from "../../../guest-tones";
import { localeOf } from "../../../locale";
import { PartList } from "../../../organisations/price-parts";
import { dots } from "../../../organisations/state";
import { Back } from "../../../organisations/station-parts";
import { cardClass, linkClass } from "../../../styles";

type Props = PageProps<"/[lang]/map/[site]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { name, address } = await getGuestSite((await params).site);
  return { title: name, description: address };
}

/** Where guests can pay: what a driver wants to know before going there. */
export default async function GuestSitePage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const m = t.publicMap;
  const site = await getGuestSite((await params).site);
  const { position } = site;
  // Said once if they are the same everywhere, as they mostly are.
  const common = samePrices(site.stations) ? site.stations[0].prices : null;
  return (
    <div className="flex animate-enter flex-col gap-6">
      <Again seconds={15} />
      <Back href={`/${lang}/map${position ? `#15/${position.latitude}/${position.longitude}` : ""}`}>{m.back}</Back>
      <div className="flex flex-col items-start gap-1">
        <h1 className="text-3xl font-semibold tracking-tight text-balance wrap-anywhere">{site.name}</h1>
        <p className="text-muted wrap-anywhere">{site.address}</p>
        {position && (
          <a
            href={`https://www.openstreetmap.org/directions?route=%3B${position.latitude}%2C${position.longitude}`}
            className={`${linkClass} mt-2 text-sm`}
          >
            {m.directions}
          </a>
        )}
      </div>
      {common && (
        <section aria-labelledby="prices" className={`${cardClass} flex flex-col gap-2 p-5`}>
          <h2 id="prices" className="text-lg font-semibold tracking-tight">
            {t.guests.prices}
          </h2>
          <PartList t={t} lang={lang} prices={common} />
          <p className="text-sm text-muted">{fill(m.reserve, { amount: money(lang, site.reserve, common.currency) })}</p>
        </section>
      )}
      <section aria-labelledby="points" className="flex flex-col gap-3">
        <h2 id="points" className="text-lg font-semibold tracking-tight">
          {m.points}
        </h2>
        {site.stations.map((station) => (
          <section key={station.code} aria-labelledby={station.code} className={`${cardClass} flex flex-col gap-3 p-5`}>
            <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
              <h3 id={station.code} className="font-semibold tracking-tight wrap-anywhere">
                {station.name}
              </h3>
              {station.plug && station.kilowatts !== null && (
                <p className="text-sm text-muted">
                  {m.plugs[station.plug]} · {kilowatts(lang, station.kilowatts)}
                </p>
              )}
            </div>
            {!common && (
              <>
                <PartList t={t} lang={lang} prices={station.prices} />
                <p className="text-sm text-muted">{fill(m.reserve, { amount: money(lang, site.reserve, station.prices.currency) })}</p>
              </>
            )}
            <ul className="flex flex-col gap-2">
              {station.points.map(({ evse, state }) => (
                <li key={evse}>
                  <Link
                    href={`/${lang}/charge/${station.code}/${evse}`}
                    className="flex min-h-11 items-center justify-between gap-3 rounded-lg border border-line px-3 py-2 transition-colors hover:bg-hover"
                  >
                    <span className="font-medium">{fill(t.stations.point, { number: String(evse) })}</span>
                    <span className="flex items-center gap-2 text-sm">
                      <span aria-hidden className={`size-2 rounded-full ${dots[TONES[state]]}`} />
                      {t.guests.states[state]}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </section>
      <div className="flex flex-col items-start gap-3">
        {site.brand.logo && <BrandMark brand={site.brand} />}
        <p className="text-sm text-muted wrap-anywhere">{fill(t.guests.runBy, { name: site.organisation })}</p>
      </div>
    </div>
  );
}
