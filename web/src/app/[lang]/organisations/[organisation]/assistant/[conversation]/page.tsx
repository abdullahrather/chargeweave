import type { Metadata } from "next";
import Link from "next/link";
import { getDictionary } from "@/i18n/dictionaries";
import { getConversation } from "@/lib/assistant";
import { namesOf, placesIn } from "@/lib/names";
import { organisationPath } from "@/lib/organisations";
import { Fresh } from "../../../../fresh";
import { localeOf } from "../../../../locale";
import { buttonClass } from "../../../../styles";
import { Exchange, Sources } from "../../../answer-parts";
import { DeleteConversationForm } from "../../../assistant-forms";
import { Chat } from "../../../chat";
import { Conversations } from "../../../conversations";
import { Back } from "../../../station-parts";
import { Written } from "../../../written";

type Props = PageProps<"/[lang]/organisations/[organisation]/assistant/[conversation]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { organisation, conversation } = await params;
  return { title: (await getConversation(await localeOf(params), organisation, conversation)).title };
}

export default async function ConversationPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const a = t.assistant;
  const { organisation: id, conversation: conversationId } = await params;
  const { title, questions, goes_on } = await getConversation(lang, id, conversationId);
  const names = await namesOf(lang, id, placesIn(questions.flatMap(({ lookups }) => lookups)));
  const base = organisationPath(lang, id);
  const exchanges = questions.map(({ id, question, answer, lookups }) => (
    <Exchange key={id} question={question}>
      <Written text={answer} />
      <Sources t={t} base={base} lookups={lookups} names={names} />
    </Exchange>
  ));
  return (
    <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_17rem]">
      <div className="flex min-w-0 flex-col gap-8">
        <div className="flex flex-col gap-3">
          <Back href={`${base}/assistant`}>{a.fresh}</Back>
          <h1 className="sr-only">{title}</h1>
        </div>
        {goes_on ? (
          <Fresh>
            <Chat t={t} base={base} conversation={conversationId} count={questions.length}>
              {exchanges}
            </Chat>
          </Fresh>
        ) : (
          <>
            <ol className="flex flex-col gap-10">{exchanges}</ol>
            <div className="flex flex-col items-start gap-3 border-t border-line pt-6">
              <p className="max-w-prose text-muted">{a.over}</p>
              <Link href={`${base}/assistant`} className={buttonClass("secondary", "sm")}>
                {a.fresh}
              </Link>
            </div>
          </>
        )}
        <div>
          <DeleteConversationForm t={t} lang={lang} organisation={id} conversation={conversationId} />
        </div>
      </div>
      <Conversations t={t} lang={lang} organisation={id} open={conversationId} />
    </div>
  );
}
