"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Organisation } from "@/lib/api/client";
import { Menu, menuItemClass } from "../menu";

export function OrganisationSwitch({ t, lang, current, all }: { t: Dictionary; lang: Locale; current: Organisation; all: Organisation[] }) {
  return (
    <Menu
      label={`${current.name}, ${t.organisations.switch}`}
      button={
        <>
          <span className="text-left text-2xl font-semibold tracking-tight wrap-anywhere">{current.name}</span>
          <svg aria-hidden viewBox="0 0 20 20" className="size-5 shrink-0 text-muted" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="m6 8 4 4 4-4" />
          </svg>
        </>
      }
      buttonClass="-ml-2 flex items-center gap-2 rounded-lg px-2 py-1 hover:bg-hover"
    >
      <ul className="max-h-72 overflow-y-auto">
        {all.map((organisation) => (
          <li key={organisation.id}>
            <Link
              href={`/${lang}/organisations/${organisation.id}/stations`}
              aria-current={organisation.id === current.id || undefined}
              className={`${menuItemClass} wrap-anywhere`}
            >
              {organisation.name}
            </Link>
          </li>
        ))}
      </ul>
      <div className="mt-1.5 border-t border-line pt-1.5">
        <Link href={`/${lang}/organisations`} className={menuItemClass}>
          {t.organisations.all}
        </Link>
      </div>
    </Menu>
  );
}

export function Tabs({ label, tabs }: { label: string; tabs: { href: string; label: string; also?: string; count?: number; countLabel?: string }[] }) {
  const pathname = usePathname();
  return (
    <nav aria-label={label} className="flex gap-1 overflow-x-auto border-b border-line">
      {tabs.map((tab) => (
        <Link
          key={tab.href}
          href={tab.href}
          aria-current={pathname === tab.href ? "page" : [tab.href, tab.also].some((start) => start && pathname.startsWith(`${start}/`)) ? "true" : undefined}
          className="flex shrink-0 items-center gap-2 border-b-2 border-transparent px-3 py-2.5 text-sm font-medium text-muted -outline-offset-2 transition-colors hover:text-foreground aria-[current]:border-primary aria-[current]:text-foreground"
        >
          {tab.label}
          {tab.count !== undefined && (
            <span className="rounded-full bg-danger-soft px-1.5 text-xs/5 font-semibold text-danger tabular-nums">
              <span aria-hidden>{tab.count > 99 ? "99+" : tab.count}</span>
              <span className="sr-only">{tab.countLabel}</span>
            </span>
          )}
        </Link>
      ))}
    </nav>
  );
}
