import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { getAssistant } from "@/lib/assistant";
import { may, organisationPath } from "@/lib/organisations";
import { Fresh } from "../../../fresh";
import { localeOf } from "../../../locale";
import { linkClass } from "../../../styles";
import { Chat } from "../../chat";
import { Conversations } from "../../conversations";

type Props = PageProps<"/[lang]/organisations/[organisation]/assistant">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).assistant.title };
}

export default async function AssistantPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const a = t.assistant;
  const { organisation: id } = await params;
  const [assistant, managing] = await Promise.all([getAssistant(lang, id), may(lang, id, "organisation.manage")]);
  if (!assistant.set_up) notFound();
  return (
    <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_17rem]">
      <div className="flex min-w-0 flex-col gap-8">
        <div className="flex max-w-prose flex-col gap-3">
          <h1 className="text-2xl font-semibold tracking-tight">{a.title}</h1>
          <p className="text-muted">{assistant.on ? a.intro : a.off}</p>
          {!assistant.on && managing && (
            <Link href={organisationPath(lang, id, "settings")} className={`${linkClass} self-start`}>
              {t.settings.title}
            </Link>
          )}
        </div>
        {assistant.on && (
          <Fresh>
            <Chat t={t} base={organisationPath(lang, id)} />
          </Fresh>
        )}
      </div>
      <Conversations t={t} lang={lang} organisation={id} />
    </div>
  );
}
