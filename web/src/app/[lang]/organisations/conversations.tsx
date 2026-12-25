import Link from "next/link";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { listConversations } from "@/lib/assistant";
import { organisationPath } from "@/lib/organisations";
import { LocalTime } from "../local-time";

/** The person's conversations with the assistant, beside the one that is open. */
export async function Conversations({ t, lang, organisation, open }: { t: Dictionary; lang: Locale; organisation: string; open?: string }) {
  const conversations = await listConversations(lang, organisation);
  const a = t.assistant;
  if (conversations.length === 0) return null;
  return (
    <nav aria-label={a.conversations} className="flex min-w-0 flex-col gap-3">
      <h2 className="font-semibold tracking-tight">{a.conversations}</h2>
      <ul className="-mx-3 flex flex-col gap-0.5">
        {conversations.map(({ id, title, changed_at }) => (
          <li key={id}>
            <Link
              href={organisationPath(lang, organisation, `assistant/${id}`)}
              aria-current={id === open ? "page" : undefined}
              className="flex flex-col gap-0.5 rounded-lg px-3 py-2 transition-colors hover:bg-hover aria-[current]:bg-hover"
            >
              <span className="line-clamp-2 text-sm font-medium wrap-anywhere">{title}</span>
              <span className="text-sm text-muted">
                <LocalTime lang={lang} at={changed_at} />
              </span>
            </Link>
          </li>
        ))}
      </ul>
      <p className="text-sm text-muted">{a.onlyYou}</p>
    </nav>
  );
}
