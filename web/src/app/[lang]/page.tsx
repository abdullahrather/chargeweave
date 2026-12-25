import Link from "next/link";
import { getDictionary } from "@/i18n/dictionaries";
import { localeOf } from "./locale";
import { buttonClass, linkClass } from "./styles";
import { Weave } from "./weave";

export default async function Home({ params }: PageProps<"/[lang]">) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  return (
    <div className="ink relative flex flex-1 items-center overflow-hidden">
      <Weave className="absolute inset-y-0 right-0 h-full w-1/2 mask-l-from-60% max-lg:hidden" />
      <div className="relative mx-auto w-full max-w-6xl px-6 py-20">
        <div className="flex max-w-xl animate-enter flex-col items-start gap-6">
          <p className="flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1 text-sm text-muted">
            <span aria-hidden className="size-2 rounded-full bg-charge" />
            {t.home.status}
          </p>
          <h1 className="text-4xl font-semibold tracking-tighter text-balance sm:text-6xl">{t.home.title}</h1>
          <p className="text-lg text-muted text-pretty">{t.home.text}</p>
          <div className="flex flex-wrap gap-3">
            <Link href={`/${lang}/sign-up`} className={buttonClass()}>
              {t.nav.signUp}
            </Link>
            <Link href={`/${lang}/map`} className={buttonClass("secondary")}>
              {t.home.map}
            </Link>
            <a href="https://github.com/abdullahrather/chargeweave" className={buttonClass("secondary")}>
              {t.home.source}
            </a>
          </div>
          <Link href={`/${lang}/developers`} className={linkClass}>
            {t.developers.link}
          </Link>
        </div>
      </div>
    </div>
  );
}
