import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { getBranding } from "@/lib/branding";
import { organisationPath, permissionsOf } from "@/lib/organisations";
import { BrandMark, brandStyle } from "../../../../brand";
import { localeOf } from "../../../../locale";
import { buttonClass } from "../../../../styles";
import { ColourForm, LogoForm } from "../../../branding-forms";
import { Back } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/settings/branding">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).branding.title };
}

export default async function BrandingPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const b = t.branding;
  const { organisation: id } = await params;
  const may = await permissionsOf(lang, id);
  if (!may("organisation.manage")) notFound();
  const brand = await getBranding(lang, id);
  const common = { t, lang, organisation: id };
  return (
    <div className="flex flex-col gap-10">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "settings")}>{t.settings.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{b.title}</h1>
        <p className="max-w-2xl text-muted">{b.intro}</p>
      </div>
      <div className="grid items-start gap-10 lg:grid-cols-[20rem_minmax(0,1fr)]">
        <div className="flex flex-col gap-10">
          <ColourForm {...common} colour={brand.colours?.fill ?? null} />
          <LogoForm {...common} there={brand.logo !== null} />
        </div>
        <section aria-labelledby="preview" className="flex min-w-0 flex-col gap-4">
          <h2 id="preview" className="text-lg font-semibold tracking-tight">
            {b.preview}
          </h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {(["light", "dark"] as const).map((scheme) => (
              <figure key={scheme} className="flex min-w-0 flex-col gap-2">
                <div className={`on-${scheme} flex flex-1 flex-col overflow-hidden rounded-xl border border-line`} style={brandStyle(brand)}>
                  <div className="flex min-h-16 items-center border-b border-line px-5 py-2">
                    <BrandMark brand={brand} />
                  </div>
                  <div className="flex flex-col items-start gap-4 p-5">
                    <span className={buttonClass()}>{b.examplePay}</span>
                    <span className="font-medium text-link">{b.exampleLink}</span>
                  </div>
                </div>
                <figcaption className="text-sm text-muted">{b[scheme]}</figcaption>
              </figure>
            ))}
          </div>
          <p className="text-sm text-muted">{b.kept}</p>
        </section>
      </div>
    </div>
  );
}
