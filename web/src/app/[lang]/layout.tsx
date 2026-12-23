import type { Metadata } from "next";
import { Inter } from "next/font/google";
import Link from "next/link";
import { getDictionary } from "@/i18n/dictionaries";
import { locales } from "@/i18n/locales";
import { localeOf } from "./locale";
import "./globals.css";

const inter = Inter({ variable: "--font-inter", subsets: ["latin"] });

export function generateStaticParams() {
  return locales.map((lang) => ({ lang }));
}

export async function generateMetadata({ params }: LayoutProps<"/[lang]">): Promise<Metadata> {
  return getDictionary(await localeOf(params)).meta;
}

export default async function RootLayout({ children, params }: LayoutProps<"/[lang]">) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const other = lang === "de" ? "en" : "de";
  return (
    <html lang={lang} className={`${inter.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col font-sans">
        <a
          href="#content"
          className="fixed top-3 left-3 z-50 -translate-y-20 rounded-lg bg-primary px-4 py-2.5 font-medium text-on-primary focus-visible:translate-y-0"
        >
          {t.nav.skip}
        </a>
        <header className="border-b border-line">
          <div className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between px-6">
            <Link href={`/${lang}`} className="text-lg font-semibold tracking-tight">
              Chargeweave
            </Link>
            <Link href={`/${other}`} hrefLang={other} lang={other} className="rounded-lg px-3 py-2 text-sm hover:bg-surface">
              {t.nav.otherLanguage}
            </Link>
          </div>
        </header>
        <main id="content" tabIndex={-1} className="flex flex-1 flex-col outline-none">
          {children}
        </main>
      </body>
    </html>
  );
}
