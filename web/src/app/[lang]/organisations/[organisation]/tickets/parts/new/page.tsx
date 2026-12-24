import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { organisationPath } from "@/lib/organisations";
import { mayOperate } from "@/lib/stations";
import { Fresh } from "../../../../../fresh";
import { localeOf } from "../../../../../locale";
import { PartForm } from "../../../../part-forms";
import { Back } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/tickets/parts/new">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).parts.add };
}

export default async function NewPartPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  if (!(await mayOperate(lang, id))) notFound();
  return (
    <div className="flex max-w-md flex-col gap-6">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "tickets/parts")}>{t.parts.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{t.parts.add}</h1>
        <p className="text-muted">{t.parts.addText}</p>
      </div>
      <Fresh>
        <PartForm t={t} lang={lang} organisation={id} />
      </Fresh>
    </div>
  );
}
