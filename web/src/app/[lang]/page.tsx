import { getDictionary } from "@/i18n/dictionaries";
import { localeOf } from "./locale";

export default async function Home({ params }: PageProps<"/[lang]">) {
  const t = getDictionary(await localeOf(params));
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col items-start justify-center gap-6 px-6 py-20">
      <p className="rounded-full border border-line bg-surface px-3 py-1 text-sm text-muted">{t.home.status}</p>
      <h1 className="text-4xl font-semibold tracking-tight text-balance sm:text-5xl">{t.home.title}</h1>
      <p className="max-w-2xl text-lg text-muted text-pretty">{t.home.text}</p>
      <a
        href="https://github.com/abdullahrather/chargeweave"
        className="rounded-lg bg-primary px-5 py-3 font-medium text-on-primary"
      >
        {t.home.source}
      </a>
    </div>
  );
}
