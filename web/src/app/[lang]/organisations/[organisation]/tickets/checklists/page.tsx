import type { Metadata } from "next";
import Link from "next/link";
import { getDictionary } from "@/i18n/dictionaries";
import { listChecklists } from "@/lib/checklists";
import { organisationPath } from "@/lib/organisations";
import { mayOperate } from "@/lib/stations";
import { localeOf } from "../../../../locale";
import { buttonClass, cardClass } from "../../../../styles";
import { Back } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/tickets/checklists">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).checklists.title };
}

export default async function ChecklistsPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const c = t.checklists;
  const { organisation: id } = await params;
  const [checklists, operator] = await Promise.all([listChecklists(lang, id), mayOperate(lang, id)]);
  const page = (name: string) => organisationPath(lang, id, `tickets${name}`);
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-3">
        <Back href={page("")}>{t.tickets.title}</Back>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h1 className="text-xl font-semibold tracking-tight">{c.title}</h1>
            <p className="max-w-2xl text-muted">{c.intro}</p>
          </div>
          {operator && (
            <Link href={page("/checklists/new")} className={buttonClass(checklists.length > 0 ? "secondary" : "primary", "sm")}>
              {c.add}
            </Link>
          )}
        </div>
      </div>
      {checklists.length > 0 ? (
        <ul className="grid items-start gap-4 lg:grid-cols-2">
          {checklists.map((checklist) => (
            <li key={checklist.id} className={`${cardClass} flex flex-col gap-3 p-5`}>
              <div className="flex items-start justify-between gap-4">
                <h2 className="font-semibold tracking-tight wrap-anywhere">{checklist.name}</h2>
                {operator && (
                  <Link href={page(`/checklists/${checklist.id}`)} aria-label={`${c.change}: ${checklist.name}`} className={buttonClass("secondary", "sm")}>
                    {c.change}
                  </Link>
                )}
              </div>
              <ol className="flex list-decimal flex-col gap-1.5 pl-5 text-sm marker:text-muted">
                {checklist.steps.map((step, at) => (
                  <li key={at} className="wrap-anywhere">
                    {step.text}
                    <span className="text-muted">
                      {step.answer !== "check" && ` · ${step.unit ?? c.answers[step.answer]}`}
                      {!step.required && ` · ${c.optional}`}
                    </span>
                  </li>
                ))}
              </ol>
            </li>
          ))}
        </ul>
      ) : (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{c.none}</p>
      )}
    </div>
  );
}
