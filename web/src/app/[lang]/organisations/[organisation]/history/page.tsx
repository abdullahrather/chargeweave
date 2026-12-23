import type { Metadata } from "next";
import Link from "next/link";
import { getDictionary } from "@/i18n/dictionaries";
import { describeEntry } from "@/lib/history";
import { HISTORY_PAGE, listHistory, organisationPath } from "@/lib/organisations";
import { LocalTime } from "../../../local-time";
import { localeOf, queryValue } from "../../../locale";
import { buttonClass, cardClass } from "../../../styles";

type Props = PageProps<"/[lang]/organisations/[organisation]/history">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).history.title };
}

export default async function HistoryPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  const before = await queryValue(searchParams, "before");
  const entries = await listHistory(lang, id, before || undefined);
  const path = organisationPath(lang, id, "history");
  return (
    <section className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h1 className="text-xl font-semibold tracking-tight">{t.history.title}</h1>
        <p className="text-muted">{t.history.intro}</p>
      </div>
      {entries.length > 0 ? (
        <ol className={`${cardClass} divide-y divide-line`}>
          {entries.map((entry) => (
            <li key={entry.id} className="flex flex-wrap justify-between gap-x-6 gap-y-1 px-5 py-3.5">
              <span className="min-w-0 wrap-anywhere">{describeEntry(t, entry)}</span>
              <span className="text-sm text-muted">
                <LocalTime lang={lang} at={entry.at} />
              </span>
            </li>
          ))}
        </ol>
      ) : (
        <p>{t.history.end}</p>
      )}
      <div className="flex flex-wrap gap-3">
        {before && (
          <Link href={path} className={buttonClass("secondary", "sm")}>
            {t.history.newest}
          </Link>
        )}
        {entries.length === HISTORY_PAGE && (
          <Link href={`${path}?before=${entries[entries.length - 1].id}`} className={buttonClass("secondary", "sm")}>
            {t.history.older}
          </Link>
        )}
      </div>
    </section>
  );
}
