import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { organisationPath } from "@/lib/organisations";
import { getSite, listSites, mayOperate } from "@/lib/stations";
import { localeOf } from "../../../../locale";
import { DeleteSiteButton, SiteForm } from "../../../station-forms";
import { GuestsForm } from "../../../stay-forms";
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
      <section className="flex flex-col gap-4 border-t border-line pt-6">
        <div className="flex flex-col gap-1">
          <h2 className="text-lg font-semibold tracking-tight">{t.guests.settings}</h2>
          <p className="text-sm text-muted">{t.guests.settingsText}</p>
        </div>
        <GuestsForm t={t} lang={lang} organisation={id} site={site.id} reserve={site.guest_reserve} />
      </section>
      <div className="border-t border-line pt-6">
        <DeleteSiteButton t={t} lang={lang} organisation={id} site={site} />
      </div>
    </section>
  );
}
