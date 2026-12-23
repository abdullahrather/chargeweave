"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { defaultLocale, hasLocale } from "@/i18n/locales";

export default function NotFound() {
  const { lang } = useParams<{ lang: string }>();
  const locale = hasLocale(lang) ? lang : defaultLocale;
  const t = getDictionary(locale);
  return (
    <div className="mx-auto flex w-full max-w-xl flex-1 flex-col items-center justify-center gap-6 px-6 py-20 text-center">
      <h1 className="text-3xl font-semibold tracking-tight">{t.notFound.title}</h1>
      <Link href={`/${locale}`} className="rounded-lg bg-primary px-5 py-3 font-medium text-on-primary">
        {t.notFound.home}
      </Link>
    </div>
  );
}
