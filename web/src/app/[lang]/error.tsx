"use client";

import { useParams } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { defaultLocale, hasLocale } from "@/i18n/locales";
import { buttonClass } from "./styles";

export default function ErrorPage({ reset }: { reset: () => void }) {
  const { lang } = useParams<{ lang: string }>();
  const t = getDictionary(hasLocale(lang) ? lang : defaultLocale);
  return (
    <div className="mx-auto flex w-full max-w-xl flex-1 flex-col items-start justify-center gap-5 px-6 py-20">
      <h1 className="text-3xl font-semibold tracking-tight text-balance">{t.error.title}</h1>
      <p className="text-muted">{t.error.text}</p>
      <button type="button" onClick={reset} className={buttonClass()}>
        {t.error.retry}
      </button>
    </div>
  );
}
