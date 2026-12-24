"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import type { Locale } from "@/i18n/locales";
import type { Dictionary } from "@/i18n/dictionaries";
import { signOut } from "@/lib/accounts";
import { Menu, menuItemClass } from "./menu";
import { initials } from "./styles";

const languages: Record<Locale, string> = { en: "English", de: "Deutsch" };

/** The same page in the other language. */
export function LanguageSwitch({ lang }: { lang: Locale }) {
  const pathname = usePathname();
  const query = useSearchParams().toString();
  const other = lang === "de" ? "en" : "de";
  return (
    <LanguageLink other={other} href={pathname.replace(/^\/\w+/, `/${other}`) + (query && `?${query}`)} />
  );
}

export function LanguageLink({ other, href }: { other: Locale; href: string }) {
  return (
    <Link href={href} hrefLang={other} lang={other} className="rounded-lg px-3 py-2 text-sm hover:bg-hover">
      {languages[other]}
    </Link>
  );
}

export function AccountMenu({ t, lang, name, email }: { t: Dictionary; lang: Locale; name: string; email: string }) {
  return (
    <div data-side="end">
      <Menu
        // Starts with the initials it shows, so people who say what they see can name it (WCAG 2.5.3).
        label={`${initials(name)}, ${t.account.menu}`}
        button={initials(name)}
        buttonClass="flex size-10 items-center justify-center rounded-full bg-primary text-sm font-semibold text-on-primary"
      >
        <div className="border-b border-line px-3 pt-1 pb-2.5">
          <p className="truncate text-sm font-medium">{name}</p>
          <p className="truncate text-sm text-muted">{email}</p>
        </div>
        <div className="pt-1.5">
          <Link href={`/${lang}/organisations`} className={menuItemClass}>
            {t.account.organisations}
          </Link>
          <Link href={`/${lang}/account`} className={menuItemClass}>
            {t.account.title}
          </Link>
          <form action={signOut}>
            <input type="hidden" name="lang" value={lang} />
            <button type="submit" className={menuItemClass}>
              {t.account.signOut}
            </button>
          </form>
        </div>
      </Menu>
    </div>
  );
}
