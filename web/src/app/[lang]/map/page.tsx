import type { Metadata } from "next";
import { getDictionary } from "@/i18n/dictionaries";
import { GuestMap } from "../guest-map";
import { localeOf } from "../locale";

type Props = PageProps<"/[lang]/map">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { title, text } = getDictionary(await localeOf(params)).publicMap;
  return { title, description: text };
}

export default async function PublicMapPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-6 py-8">
      <div className="flex flex-col gap-1">
        <h1 className="text-3xl font-semibold tracking-tight text-balance">{t.publicMap.title}</h1>
        <p className="text-muted text-pretty">{t.publicMap.text}</p>
      </div>
      <GuestMap t={t} lang={lang} />
    </div>
  );
}
