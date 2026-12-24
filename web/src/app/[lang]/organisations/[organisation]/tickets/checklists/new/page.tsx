import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { organisationPath } from "@/lib/organisations";
import { mayOperate } from "@/lib/stations";
import { Fresh } from "../../../../../fresh";
import { localeOf } from "../../../../../locale";
import { ChecklistEditor } from "../../../../checklist-editor";
import { Back } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/tickets/checklists/new">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).checklists.add };
}

export default async function NewChecklistPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  if (!(await mayOperate(lang, id))) notFound();
  const back = organisationPath(lang, id, "tickets/checklists");
  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <div className="flex flex-col gap-3">
        <Back href={back}>{t.checklists.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{t.checklists.add}</h1>
      </div>
      <Fresh>
        <ChecklistEditor t={t} lang={lang} organisation={id} back={back} />
      </Fresh>
    </div>
  );
}
