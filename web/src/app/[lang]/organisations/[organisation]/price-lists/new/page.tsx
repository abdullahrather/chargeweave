import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { connection } from "next/server";
import { getDictionary } from "@/i18n/dictionaries";
import { organisationPath } from "@/lib/organisations";
import { todayInGermany } from "@/lib/price-days";
import { mayOperate } from "@/lib/stations";
import { Fresh } from "../../../../fresh";
import { localeOf } from "../../../../locale";
import { PriceEditor } from "../../../price-editor";
import { Back } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/price-lists/new">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).priceLists.add };
}

export default async function NewPriceListPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  if (!(await mayOperate(lang, id))) notFound();
  await connection();
  const back = organisationPath(lang, id, "price-lists");
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-3">
        <Back href={back}>{t.priceLists.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{t.priceLists.add}</h1>
      </div>
      <Fresh>
        <PriceEditor t={t} lang={lang} organisation={id} today={todayInGermany(new Date())} back={back} />
      </Fresh>
    </div>
  );
}
