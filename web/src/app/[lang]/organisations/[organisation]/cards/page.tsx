import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import type { Card } from "@/lib/api/client";
import { CARDS_PAGE, listCards } from "@/lib/cards";
import { getOrganisation, organisationPath, permissionsOf } from "@/lib/organisations";
import { getPlugAndCharge } from "@/lib/plug-and-charge";
import { listVehicles } from "@/lib/vehicles";
import { day } from "@/lib/units";
import { localeOf, queryValue } from "../../../locale";
import { buttonClass, cardClass, inputClass, linkClass } from "../../../styles";
import { AddCardForm, AddContractForm, BlockCardButton, CardAtPartnersButton, CardVehicleForm, DeleteCardButton, RenewContractButton } from "../../card-forms";
import { State } from "../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/cards">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).cards.title };
}

export default async function CardsPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  const [search, before, number, vehicle] = await Promise.all(
    ["search", "before", "number", "vehicle"].map((name) => queryValue(searchParams, name)),
  );
  const [organisation, may] = await Promise.all([getOrganisation(lang, id), permissionsOf(lang, id)]);
  if (!may("fleet.manage")) notFound();
  const [cards, vehicles, contracts] = await Promise.all([
    listCards(lang, id, { search: search || undefined, before: before || undefined }),
    listVehicles(lang, id),
    // Those who may not look still get the form, and hear it if Plug and Charge is off.
    !may("network.manage") || getPlugAndCharge(lang, id).then(({ root }) => root !== null),
  ]);
  const path = organisationPath(lang, id, "cards");
  const older = new URLSearchParams({ ...(search && { search }), before: cards.at(-1)?.id ?? "" });
  const common = { t, lang, organisation: organisation.id };
  const c = t.cards;
  return (
    <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <section className="flex min-w-0 flex-col gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="text-xl font-semibold tracking-tight">{c.title}</h1>
          <p className="text-muted">
            {organisation.accept_unknown_cards ? c.unknownAccepted : c.unknownRefused}{" "}
            {may("organisation.manage") && (
              <Link href={organisationPath(lang, id, "settings")} className={linkClass}>
                {c.change}
              </Link>
            )}
          </p>
        </div>
        <form action={path} role="search" className="flex gap-3">
          <input type="search" name="search" defaultValue={search} key={search} aria-label={c.search} placeholder={c.search} maxLength={100} className={inputClass} />
          <button type="submit" className={buttonClass("secondary")}>
            {c.find}
          </button>
        </form>
        {cards.length > 0 ? (
          <ul className={`${cardClass} divide-y divide-line`}>
            {cards.map((card) => (
              <li key={card.id} className="flex flex-wrap items-center gap-x-6 gap-y-3 px-5 py-4">
                <div className="min-w-0 flex-1 basis-56">
                  <p className="font-medium wrap-anywhere">{card.label}</p>
                  <p className="font-mono text-sm text-muted wrap-anywhere">{card.number}</p>
                  {card.expires_at && (
                    <p className="text-sm text-muted">
                      {c.until} <time dateTime={card.expires_at}>{day(lang, card.expires_at)}</time>
                    </p>
                  )}
                </div>
                {card.contract_ends_at && <p className="text-sm text-muted">{c.contract}</p>}
                {card.at_partners && <p className="text-sm text-muted">{c.alsoAtPartners}</p>}
                <CardState t={t} card={card} />
                {vehicles.length > 0 && <CardVehicleForm key={card.vehicle_id} {...common} card={card} vehicles={vehicles} />}
                <div className="flex flex-wrap items-center gap-3">
                  {card.contract_ends_at && <RenewContractButton {...common} card={card} />}
                  {!card.contract_ends_at && (organisation.roaming || card.at_partners) && <CardAtPartnersButton {...common} card={card} />}
                  <BlockCardButton {...common} card={card} />
                  <DeleteCardButton {...common} card={card} />
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-muted">{search ? c.notFound : before ? c.end : c.none}</p>
        )}
        <div className="flex flex-wrap gap-3">
          {(before || search) && (
            <Link href={path} className={buttonClass("secondary", "sm")}>
              {c.all}
            </Link>
          )}
          {cards.length === CARDS_PAGE && (
            <Link href={`${path}?${older}`} className={buttonClass("secondary", "sm")}>
              {c.older}
            </Link>
          )}
        </div>
      </section>
      <section className="flex flex-col gap-4">
        <h2 className="text-xl font-semibold tracking-tight">{c.add}</h2>
        <AddCardForm key={`${number} ${vehicle}`} {...common} vehicles={vehicles} roaming={organisation.roaming} number={number} vehicle={vehicle} />
        {contracts && (
          <>
            <h2 className="mt-6 text-xl font-semibold tracking-tight">{c.addContract}</h2>
            <p className="text-muted">{c.contractText}</p>
            <AddContractForm {...common} vehicles={vehicles} />
          </>
        )}
      </section>
    </div>
  );
}

function CardState({ t, card }: { t: ReturnType<typeof getDictionary>; card: Card }) {
  if (card.blocked) return <State tone="danger">{t.cards.blocked}</State>;
  if (card.expired) return <State tone="off">{t.cards.expired}</State>;
  return <State tone="free">{t.cards.valid}</State>;
}
