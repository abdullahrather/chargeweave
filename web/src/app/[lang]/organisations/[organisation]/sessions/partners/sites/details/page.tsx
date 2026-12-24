import type { Metadata } from "next";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { PartnerSiteDetails, PartnerTariff } from "@/lib/api/client";
import { listCards } from "@/lib/cards";
import { getPartnerSite } from "@/lib/elsewhere";
import { getOrganisation, organisationPath } from "@/lib/organisations";
import { describeLimits, KINDS } from "@/lib/partner-prices";
import type { Tone } from "@/lib/station-state";
import { kilowatts, unitPrice } from "@/lib/units";
import { Live } from "../../../../../../live";
import { localeOf, queryValue } from "../../../../../../locale";
import { cardClass } from "../../../../../../styles";
import { StartAtPartner } from "../../../../../partner-commands";
import { Back, State } from "../../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/sessions/partners/sites/details">;
type Point = PartnerSiteDetails["charging_points"][number];

const TONES: Record<Point["state"], Tone> = { free: "free", taken: "busy", out_of_order: "danger", unknown: "off" };
const MOST_CARDS = 100;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).elsewhere.sites };
}

export default async function PartnerSitePage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const e = t.elsewhere;
  const [partner_id, country_code, party_id, place] = await Promise.all(["partner", "country", "party", "id"].map((name) => queryValue(searchParams, name)));
  const { id, permissions } = await getOrganisation(lang, (await params).organisation);
  const starting = permissions.includes("fleet.manage");
  const [site, cards] = await Promise.all([
    getPartnerSite(lang, id, { partner_id, country_code, party_id, id: place }),
    starting ? listCards(lang, id, { at_partners: true, limit: MOST_CARDS }) : [],
  ]);
  const heading = "text-lg font-semibold tracking-tight";
  const plug = (one: Point["connectors"][number]) => `${(t.publicMap.plugs as Record<string, string>)[one.plug] ?? one.plug} · ${kilowatts(lang, Number(one.kilowatts))}`;
  const several = site.tariffs.length > 1;
  const pricesOf = (number: number) => fill(e.pricesNumber, { number: String(number + 1) });
  const points = site.charging_points.flatMap((point) =>
    point.connectors.map((one) => ({ evse: point.uid, connector: one.id, label: `${point.number ?? point.uid} · ${plug(one)}` })),
  );
  return (
    <div className="flex max-w-3xl flex-col gap-10">
      <Live />
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "sessions/partners/sites")}>{e.sites}</Back>
        <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{site.name ?? site.address}</h1>
        <p className="text-muted wrap-anywhere">
          {[site.name && site.address, [site.postal_code, site.city].filter(Boolean).join(" ")].filter(Boolean).join(", ")} · {fill(e.of, { partner: site.partner })}
        </p>
      </div>
      <section className="flex flex-col gap-3">
        <h2 className={heading}>{e.points}</h2>
        {site.charging_points.length > 0 ? (
          <ul className={`${cardClass} divide-y divide-line`}>
            {site.charging_points.map((point) => (
              <li key={point.uid} className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2 px-5 py-3.5">
                <div className="flex min-w-0 flex-col wrap-anywhere">
                  <span className="font-medium">{point.number ?? point.uid}</span>
                  {point.connectors.map((one) => (
                    <span key={one.id} className="text-sm text-muted">
                      {plug(one)}
                      {several && one.tariff_ids.map((tariff) => ` · ${pricesOf(site.tariffs.findIndex((known) => known.id === tariff))}`)}
                    </span>
                  ))}
                </div>
                <State tone={TONES[point.state]}>{e.states[point.state]}</State>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-muted">{e.noPoints}</p>
        )}
      </section>
      <section className="flex flex-col gap-3">
        <h2 className={heading}>{e.prices}</h2>
        {site.tariffs.length > 0 ? (
          site.tariffs.map((tariff, number) => <Tariff key={tariff.id} t={t} lang={lang} tariff={tariff} title={several ? pricesOf(number) : undefined} />)
        ) : (
          <p className="text-muted">{e.noPrices}</p>
        )}
      </section>
      {starting && points.length > 0 && (
        <section className="flex flex-col gap-4">
          <h2 className={heading}>{e.start}</h2>
          <p className="text-muted">{cards.length > 0 ? e.startText : e.noCards}</p>
          {cards.length > 0 && (
            <StartAtPartner
              t={t}
              lang={lang}
              organisation={id}
              whose={{ partner_id, country_code: site.country_code, party_id: site.party_id }}
              location={site.id}
              points={points}
              cards={cards.map(({ id, label }) => ({ id, label }))}
              hint={cards.length === MOST_CARDS ? fill(e.cardHint, { count: String(MOST_CARDS) }) : undefined}
            />
          )}
        </section>
      )}
    </div>
  );
}

function Tariff({ t, lang, tariff, title }: { t: Dictionary; lang: Locale; tariff: PartnerTariff; title?: string }) {
  const e = t.elsewhere;
  const { kinds, per } = t.priceLists;
  const words = tariff.texts[lang] ?? tariff.texts.en;
  const amount = (value: string) => unitPrice(lang, Number(value), tariff.currency);
  const notes = [
    tariff.prices.length > 1 && e.firstCounts,
    tariff.least_net !== null && fill(e.atLeast, { amount: amount(tariff.least_net) }),
    tariff.most_net !== null && fill(e.atMost, { amount: amount(tariff.most_net) }),
    words && fill(e.ownWords, { text: words }),
  ].filter(Boolean);
  return (
    <div className={`${cardClass} flex flex-col gap-2 px-5 py-3.5`}>
      {title && <h3 className="font-medium">{title}</h3>}
      <ul className="divide-y divide-line">
        {tariff.prices.map(({ kind, net, gross, limits }, number) => (
          <li key={number} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-0.5 py-2">
            <span>
              {kinds[KINDS[kind]]}
              <span className="block text-sm text-muted empty:hidden">{describeLimits(t, lang, limits)}</span>
            </span>
            <span className="ml-auto text-right tabular-nums">
              <span className="font-semibold">{amount(gross ?? net ?? "0")}</span>
              <span className="text-muted">{per[KINDS[kind]]}</span>
              <span className="block text-sm text-muted">{gross === null ? e.withoutTax : net === null ? e.withTax : fill(e.net, { price: amount(net) })}</span>
            </span>
          </li>
        ))}
      </ul>
      {notes.length > 0 && <p className="text-sm text-muted wrap-anywhere">{notes.join(" ")}</p>}
    </div>
  );
}
