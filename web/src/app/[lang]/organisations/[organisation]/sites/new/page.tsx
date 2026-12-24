import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { may, organisationPath } from "@/lib/organisations";
import { listSites } from "@/lib/stations";
import { Fresh } from "../../../../fresh";
import { localeOf } from "../../../../locale";
import { SiteForm } from "../../../station-forms";
import { Back } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/sites/new">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).sites.add };
}

export default async function NewSitePage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  const [sites, operator] = await Promise.all([listSites(lang, id), may(lang, id, "network.manage")]);
  if (!operator) notFound();
  return (
    <section className="flex max-w-md flex-col gap-6">
      <Back href={organisationPath(lang, id, "stations")}>{t.stations.title}</Back>
      <div className="flex flex-col gap-1">
        <h1 className="text-xl font-semibold tracking-tight">{t.sites.add}</h1>
        <p className="text-muted">{t.sites.addIntro}</p>
      </div>
      <Fresh>
        <SiteForm t={t} lang={lang} organisation={id} around={sites.flatMap(({ position }) => position ?? [])} />
      </Fresh>
    </section>
  );
}
