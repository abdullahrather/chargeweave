import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { may, organisationPath } from "@/lib/organisations";
import { gatewayAddress, getSite } from "@/lib/stations";
import { Fresh } from "../../../../../fresh";
import { localeOf } from "../../../../../locale";
import { AddStationForm } from "../../../../station-forms";
import { Back } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/sites/[site]/new-station">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).stations.add };
}

export default async function NewStationPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id, site: siteId } = await params;
  const [site, operator] = await Promise.all([getSite(lang, id, siteId), may(lang, id, "network.manage")]);
  if (!operator) notFound();
  return (
    <section className="flex max-w-md flex-col gap-6">
      <Back href={organisationPath(lang, id, "stations")}>{t.stations.title}</Back>
      <h1 className="text-xl font-semibold tracking-tight wrap-anywhere">{fill(t.stations.addTo, { name: site.name })}</h1>
      <Fresh>
        <AddStationForm t={t} lang={lang} organisation={id} site={site.id} address={gatewayAddress(id)} />
      </Fresh>
    </section>
  );
}
