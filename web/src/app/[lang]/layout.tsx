import type { Metadata, Viewport } from "next";
import { Geist } from "next/font/google";
import Link from "next/link";
import { unstable_rethrow } from "next/navigation";
import { Suspense } from "react";
import { getDictionary } from "@/i18n/dictionaries";
import { locales, type Locale } from "@/i18n/locales";
import type { Me } from "@/lib/api/client";
import { currentUser } from "@/lib/session";
import { AccountMenu, LanguageLink, LanguageSwitch } from "./header-parts";
import { localeOf } from "./locale";
import { Logo } from "./logo";
import { buttonClass } from "./styles";
import "./globals.css";

const geist = Geist({ variable: "--font-geist", subsets: ["latin"] });

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f6f8fc" },
    { media: "(prefers-color-scheme: dark)", color: "#0b1020" },
  ],
};

export function generateStaticParams() {
  return locales.map((lang) => ({ lang }));
}

export async function generateMetadata({ params }: LayoutProps<"/[lang]">): Promise<Metadata> {
  const { title, description } = getDictionary(await localeOf(params)).meta;
  return {
    // Where the picture for shared links is. Read when the website is built.
    metadataBase: new URL(process.env.WEB_URL ?? "http://localhost:3000"),
    title: { default: title, template: `%s · ${title}` },
    description,
  };
}

export default async function RootLayout({ children, params }: LayoutProps<"/[lang]">) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const other = lang === "de" ? "en" : "de";
  return (
    <html lang={lang} className={`${geist.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col font-sans">
        <a
          href="#content"
          className="fixed top-3 left-3 z-50 -translate-y-20 rounded-lg bg-primary px-4 py-2.5 font-medium text-on-primary focus-visible:translate-y-0"
        >
          {t.nav.skip}
        </a>
        <header className="site-header border-b border-line">
          <div className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between px-6">
            <Link href={`/${lang}`} className="flex items-center gap-2.5 text-lg font-semibold tracking-tight">
              <Logo className="size-8" />
              Chargeweave
            </Link>
            <div className="flex items-center gap-2">
              <Suspense fallback={<LanguageLink other={other} href={`/${other}`} />}>
                <LanguageSwitch lang={lang} />
              </Suspense>
              <Suspense fallback={<div className="size-10" />}>
                <Account lang={lang} />
              </Suspense>
            </div>
          </div>
        </header>
        <main id="content" tabIndex={-1} className="flex flex-1 flex-col outline-none">
          {children}
        </main>
      </body>
    </html>
  );
}

async function Account({ lang }: { lang: Locale }) {
  const t = getDictionary(lang);
  let user: Me | null = null;
  try {
    user = await currentUser();
  } catch (error) {
    // Pages that need the API say so themselves; the header must not take the others down.
    unstable_rethrow(error);
    console.error("The API can't be reached", error);
  }
  if (user) return <AccountMenu t={t} lang={lang} name={user.name} email={user.email} />;
  return (
    <Link href={`/${lang}/sign-in`} className={buttonClass("secondary", "sm")}>
      {t.nav.signIn}
    </Link>
  );
}
