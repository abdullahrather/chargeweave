"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export function Navigation({ label, links }: { label: string; links: { href: string; label: string; english?: boolean }[] }) {
  const pathname = usePathname();
  return (
    <nav aria-label={label} className="sticky top-6 max-h-[calc(100dvh-3rem)] overflow-y-auto max-lg:hidden">
      <ul className="flex flex-col gap-0.5">
        {links.map((link) => (
          <li key={link.href}>
            <Link
              href={link.href}
              lang={link.english ? "en" : undefined}
              aria-current={pathname === link.href ? "page" : undefined}
              className="block rounded-lg px-3 py-1.5 text-sm text-muted -outline-offset-2 transition-colors hover:bg-hover hover:text-foreground aria-[current]:bg-hover aria-[current]:font-medium aria-[current]:text-foreground"
            >
              {link.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
