import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { listChecklists } from "@/lib/checklists";
import { organisationPath } from "@/lib/organisations";
import { mayOperate } from "@/lib/stations";
import { Fresh } from "../../../../../fresh";
import { localeOf } from "../../../../../locale";
import { ChecklistEditor, DeleteChecklistButton } from "../../../../checklist-editor";
import { Back } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/tickets/checklists/[checklist]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).checklists.change };
}

export default async function ChecklistPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const c = t.checklists;
  const { organisation: id, checklist: checklistId } = await params;
  const [checklists, operator] = await Promise.all([listChecklists(lang, id), mayOperate(lang, id)]);
  const checklist = checklists.find(({ id }) => id === checklistId);
  if (!checklist || !operator) notFound();
  const back = organisationPath(lang, id, "tickets/checklists");
  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <div className="flex flex-col gap-3">
        <Back href={back}>{c.title}</Back>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{checklist.name}</h1>
          <DeleteChecklistButton t={t} lang={lang} organisation={id} checklist={checklist} />
        </div>
        <p className="text-muted">{c.changeText}</p>
      </div>
      <Fresh>
        <ChecklistEditor t={t} lang={lang} organisation={id} checklist={checklist} back={back} />
      </Fresh>
    </div>
  );
}
