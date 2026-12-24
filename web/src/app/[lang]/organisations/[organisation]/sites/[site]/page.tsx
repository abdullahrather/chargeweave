import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { getAgreement } from "@/lib/ledger";
import { organisationPath, permissionsOf } from "@/lib/organisations";
import { getSite, listSites } from "@/lib/stations";
import { localeOf } from "../../../../locale";
import { money, quantity } from "@/lib/units";
import { AgreementForm } from "../../../agreement-form";
import { ShareSiteForm, UnshareSiteButton } from "../../../roaming-forms";
import { DeleteSiteButton, SiteForm } from "../../../station-forms";
import { GuestsForm } from "../../../stay-forms";
import { Back } from "../../../station-parts";
import { cardClass } from "../../../../styles";

type Props = PageProps<"/[lang]/organisations/[organisation]/sites/[site]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).sites.edit };
}

export default async function SitePage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id, site: siteId } = await params;
  const [site, sites, may] = await Promise.all([getSite(lang, id, siteId), listSites(lang, id), permissionsOf(lang, id)]);
  const [managing, pricing, billing] = [may("network.manage"), may("prices.manage"), may("billing.manage")];
  if (!managing && !pricing && !billing) notFound();
  const agreement = billing ? await getAgreement(lang, id, siteId) : null;
  const s = t.settlements;
  return (
    <section className="flex max-w-md flex-col gap-6">
      <Back href={organisationPath(lang, id, "stations")}>{t.stations.title}</Back>
      <h1 className="text-xl font-semibold tracking-tight">{t.sites.edit}</h1>
      {managing && <SiteForm t={t} lang={lang} organisation={id} site={site} around={sites.flatMap(({ position }) => position ?? [])} />}
      {pricing && (
        <section className="flex flex-col gap-4 border-t border-line pt-6">
          <div className="flex flex-col gap-1">
            <h2 className="text-lg font-semibold tracking-tight">{t.guests.settings}</h2>
            <p className="text-sm text-muted">{t.guests.settingsText}</p>
          </div>
          <GuestsForm t={t} lang={lang} organisation={id} site={site.id} reserve={site.guest_reserve} />
        </section>
      )}
      {managing && (
        <section className="flex flex-col gap-4 border-t border-line pt-6">
          <div className="flex flex-col gap-1">
            <h2 className="text-lg font-semibold tracking-tight">{t.roaming.share}</h2>
            <p className="text-sm text-muted">{t.roaming.shareText}</p>
          </div>
          <ShareSiteForm t={t} lang={lang} organisation={id} site={site} />
          {site.roaming && <UnshareSiteButton t={t} lang={lang} organisation={id} site={site} />}
        </section>
      )}
      {billing && (
        <section className="flex flex-col gap-4 border-t border-line pt-6">
          <div className="flex flex-col gap-1">
            <h2 className="text-lg font-semibold tracking-tight">{s.siteTitle}</h2>
            <p className="text-sm text-muted">{s.siteText}</p>
          </div>
          {agreement && (
            <div className={`${cardClass} flex flex-col gap-1 px-5 py-4`}>
              <h3 className="text-sm text-muted">{s.soFar}</h3>
              {agreement.so_far.length === 0 && <p>{s.nothingYet}</p>}
              {agreement.so_far.map((one) => (
                <p key={one.currency} className="flex flex-col tabular-nums">
                  <span className="text-2xl font-semibold tracking-tight">{money(lang, one.amount, one.currency)}</span>
                  <span className="text-sm text-muted">{fill(s.of, { revenue: money(lang, one.revenue, one.currency), kwh: quantity(lang, one.kwh, "kWh") })}</span>
                </p>
              ))}
            </div>
          )}
          <AgreementForm t={t} lang={lang} organisation={id} site={site.id} agreement={agreement} />
        </section>
      )}
      {managing && (
        <div className="border-t border-line pt-6">
          <DeleteSiteButton t={t} lang={lang} organisation={id} site={site} />
        </div>
      )}
    </section>
  );
}
