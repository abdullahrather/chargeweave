import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { organisationPath } from "@/lib/organisations";
import { getSite, listSites, mayOperate } from "@/lib/stations";
import { localeOf } from "../../../../locale";
import { DeleteSiteButton, SiteForm } from "../../../station-forms";
import { Back } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/sites/[site]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).sites.edit };
}

export default async function SitePage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id, site: siteId } = await params;
  const [site, sites, operator] = await Promise.all([getSite(lang, id, siteId), listSites(lang, id), mayOperate(lang, id)]);
  if (!operator) notFound();
  return (
    <section className="flex max-w-md flex-col gap-6">
      <Back href={organisationPath(lang, id, "stations")}>{t.stations.title}</Back>
      <h1 className="text-xl font-semibold tracking-tight">{t.sites.edit}</h1>
      <SiteForm t={t} lang={lang} organisation={id} site={site} around={sites.flatMap(({ position }) => position ?? [])} />
      <div className="border-t border-line pt-6">
        <DeleteSiteButton t={t} lang={lang} organisation={id} site={site} />
      </div>
    </section>
  );
}
