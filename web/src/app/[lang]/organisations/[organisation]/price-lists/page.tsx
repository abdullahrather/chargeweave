import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { organisationPath } from "@/lib/organisations";
import { countsAt } from "@/lib/price-drafts";
import { listPriceLists } from "@/lib/price-lists";
import { mayOperate } from "@/lib/stations";
import { localeOf } from "../../../locale";
import { buttonClass, cardClass } from "../../../styles";
import { PartList } from "../../price-parts";
import { State } from "../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/price-lists">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).priceLists.title };
}

export default async function PriceListsPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const p = t.priceLists;
  const { organisation: id } = await params;
  const [lists, operator] = await Promise.all([listPriceLists(lang, id), mayOperate(lang, id)]);
  await connection();
  const now = new Date().getTime();
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="text-xl font-semibold tracking-tight">{p.title}</h1>
          <p className="max-w-2xl text-muted">{p.intro}</p>
        </div>
        {operator && (
          <Link href={organisationPath(lang, id, "price-lists/new")} className={buttonClass(lists.length > 0 ? "secondary" : "primary", "sm")}>
            {p.add}
          </Link>
        )}
      </div>
      {lists.length > 0 ? (
        <ul className="grid items-start gap-4 lg:grid-cols-2">
          {lists.map((list) => {
            const counts = countsAt(list.versions, now);
            const places = list.sites.length + list.stations.length;
            return (
              <li key={list.id} className={`${cardClass} flex flex-col gap-3 p-5`}>
                <div className="flex flex-wrap items-center gap-3">
                  <h2 className="font-semibold tracking-tight wrap-anywhere">
                    <Link href={organisationPath(lang, id, `price-lists/${list.id}`)} className="underline-offset-4 hover:underline">
                      {list.name}
                    </Link>
                  </h2>
                  {list.usual && <State tone="free">{p.usual}</State>}
                </div>
                {counts && <PartList t={t} lang={lang} prices={counts.prices} />}
                {places > 0 && <p className="text-sm text-muted">{fill(p.chosenAt, { places: [...list.sites, ...list.stations].map(({ name }) => name).join(", ") })}</p>}
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{p.none}</p>
      )}
    </div>
  );
}
