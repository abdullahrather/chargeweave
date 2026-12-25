import Link from "next/link";
import type { ReactNode } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Lookup } from "@/lib/api/client";
import { sourcesOf } from "@/lib/sources";

const chip = "inline-flex max-w-full rounded-full border border-line bg-surface px-2.5 py-0.5 text-sm wrap-anywhere";

/** What was looked up, as links to the pages that show the same. */
export function Sources({ t, base, lookups, names = {} }: { t: Dictionary; base: string; lookups: Lookup[]; names?: Record<string, string> }) {
  const a = t.assistant;
  if (lookups.length === 0) return null;
  return (
    <div className="flex flex-col gap-2">
      <p className="text-sm text-muted">{a.lookedUp}</p>
      <ul aria-label={a.lookedUp} className="flex flex-wrap gap-2">
        {sourcesOf(lookups).map(({ operation, page, about }) => {
          const what = a.sources[operation] ?? a.otherSource;
          const text = about && names[about] ? `${what}: ${names[about]}` : what;
          return (
            <li key={`${operation} ${page} ${about}`} className="max-w-full animate-enter">
              {page ? (
                <Link href={`${base}/${page}`} className={`${chip} font-medium text-link transition-colors hover:bg-hover`}>
                  {text}
                </Link>
              ) : (
                <span className={`${chip} text-muted`}>{text}</span>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** Says that it still goes on. */
export function Looking({ t }: { t: Dictionary }) {
  return (
    <p className="flex items-center gap-2.5 text-muted">
      <span aria-hidden className="size-2.5 animate-pulse rounded-full bg-primary" />
      {t.assistant.looking}
    </p>
  );
}

/** A question and what came of it. */
export function Exchange({ question, children }: { question: string; children: ReactNode }) {
  return (
    <li className="flex flex-col gap-4">
      <h2 className="ml-auto max-w-[85%] rounded-2xl rounded-br-md bg-hover px-4 py-2.5 whitespace-pre-line wrap-anywhere">{question}</h2>
      {children}
    </li>
  );
}
