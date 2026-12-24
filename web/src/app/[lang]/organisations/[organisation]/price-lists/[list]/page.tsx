import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { getDictionary } from "@/i18n/dictionaries";
import { may, organisationPath } from "@/lib/organisations";
import { todayInGermany } from "@/lib/price-days";
import { countsAt } from "@/lib/price-drafts";
import { getPriceList } from "@/lib/price-lists";
import { listSites, listStations } from "@/lib/stations";
import { Fresh } from "../../../../fresh";
import { LocalTime } from "../../../../local-time";
import { localeOf, queryValue } from "../../../../locale";
import { buttonClass, cardClass } from "../../../../styles";
import { PriceEditor } from "../../../price-editor";
import { ChooseForm, DeletePriceListButton, MakeUsualButton, RenamePriceListForm, UnchooseButton, WithdrawButton } from "../../../price-list-forms";
import { PartList } from "../../../price-parts";
import { Back, State } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/price-lists/[list]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const lang = await localeOf(params);
  const { organisation, list } = await params;
  return { title: (await getPriceList(lang, organisation, list)).name };
}

export default async function PriceListPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const p = t.priceLists;
  const { organisation: id, list: listId } = await params;
  const [list, operator, change] = await Promise.all([getPriceList(lang, id, listId), may(lang, id, "prices.manage"), queryValue(searchParams, "change")]);
  await connection();
  const now = new Date().getTime();
  const path = organisationPath(lang, id, `price-lists/${list.id}`);
  const counts = countsAt(list.versions, now);
  const coming = list.versions.filter(({ valid_from }) => Date.parse(valid_from) > now).toReversed();
  const past = list.versions.slice(coming.length + 1);
  const common = { t, lang, organisation: id, list: { id: list.id, name: list.name } };
  const heading = (
    <div className="flex flex-col gap-3">
      <Back href={organisationPath(lang, id, "price-lists")}>{p.title}</Back>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{list.name}</h1>
        {list.usual && <State tone="free">{p.usual}</State>}
      </div>
    </div>
  );
  if (change && operator) {
    return (
      <div className="flex flex-col gap-8">
        {heading}
        <Fresh>
          <PriceEditor {...common} prices={(coming.at(-1) ?? counts)?.prices} today={todayInGermany(new Date())} back={path} />
        </Fresh>
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-8">
      {heading}
      <div className={operator ? "grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]" : "flex flex-col gap-8"}>
        <div className="flex min-w-0 flex-col gap-8">
          {counts && (
            <section className={`${cardClass} flex flex-col gap-3 p-5`}>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="font-semibold tracking-tight">{p.nowTitle}</h2>
                {operator && (
                  <Link href={`${path}?change=yes`} className={buttonClass("primary", "sm")}>
                    {p.change}
                  </Link>
                )}
              </div>
              <PartList t={t} lang={lang} prices={counts.prices} />
              <p className="text-sm text-muted">
                {p.since} <LocalTime lang={lang} at={counts.valid_from} />
              </p>
            </section>
          )}
          {coming.map((version) => (
            <section key={version.id} className="flex flex-col gap-3 rounded-xl border border-dashed border-line p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="font-semibold tracking-tight">
                  {p.comes} <LocalTime lang={lang} at={version.valid_from} />
                </h2>
                {operator && <WithdrawButton {...common} version={version.id} />}
              </div>
              <PartList t={t} lang={lang} prices={version.prices} />
            </section>
          ))}
          {past.length > 0 && (
            <section className="flex flex-col gap-3">
              <h2 className="font-semibold tracking-tight">{p.past}</h2>
              <p className="text-sm text-muted">{p.pastText}</p>
              {past.map((version) => (
                <details key={version.id} className={cardClass}>
                  <summary className="cursor-pointer px-5 py-3 text-sm font-medium">
                    {p.since} <LocalTime lang={lang} at={version.valid_from} />
                  </summary>
                  <div className="border-t border-line px-5 py-3">
                    <PartList t={t} lang={lang} prices={version.prices} />
                  </div>
                </details>
              ))}
            </section>
          )}
        </div>
        <aside className="flex flex-col gap-8">
          <section className="flex flex-col gap-3">
            <h2 className="font-semibold tracking-tight">{p.whereTitle}</h2>
            <p className="text-sm text-muted">{list.usual ? p.usualText : p.whereText}</p>
            <ul className="flex flex-col gap-2 empty:hidden">
              {[...list.sites.map((one) => ({ ...one, kind: "site" })), ...list.stations.map((one) => ({ ...one, kind: "station" }))].map(({ id: place, name, kind }) => (
                <li key={place} className="flex items-center justify-between gap-3 text-sm">
                  <span className="wrap-anywhere">{name}</span>
                  {operator && <UnchooseButton {...common} where={`${kind} ${place}`} name={name} />}
                </li>
              ))}
            </ul>
            {operator && <Choosing {...common} usual={list.usual} chosen={[...list.sites, ...list.stations].map(({ id }) => id)} />}
          </section>
          {operator && (
            <section className="flex flex-col gap-6">
              <RenamePriceListForm key={list.name} {...common} />
              <DeletePriceListButton {...common} />
            </section>
          )}
        </aside>
      </div>
    </div>
  );
}

async function Choosing({ usual, chosen, ...common }: { usual: boolean; chosen: string[] } & Parameters<typeof MakeUsualButton>[0]) {
  const [sites, stations] = await Promise.all([listSites(common.lang, common.organisation), listStations(common.lang, common.organisation)]);
  const left = (all: { id: string; name: string }[]) => all.filter(({ id }) => !chosen.includes(id)).map(({ id, name }) => ({ id, name }));
  return (
    <>
      {!usual && <MakeUsualButton {...common} />}
      {left(sites).length + left(stations).length > 0 && <ChooseForm {...common} sites={left(sites)} stations={left(stations)} />}
    </>
  );
}
