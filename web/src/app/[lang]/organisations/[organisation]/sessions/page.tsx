import type { Metadata } from "next";
import Link from "next/link";
import { getDictionary } from "@/i18n/dictionaries";
import { getOrganisation, organisationPath } from "@/lib/organisations";
import { listSessions } from "@/lib/stations";
import { Live } from "../../../live";
import { localeOf, queryValue } from "../../../locale";
import { buttonClass } from "../../../styles";
import { Sessions } from "../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/sessions">;

const PAGE = 50;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).sessions.title };
}

export default async function SessionsPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  const before = await queryValue(searchParams, "before");
  const [sessions, { permissions, roaming }] = await Promise.all([listSessions(lang, id, { before: before || undefined, limit: PAGE }), getOrganisation(lang, id)]);
  const path = organisationPath(lang, id, "sessions");
  return (
    <section className="flex flex-col gap-4">
      <Live />
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-xl font-semibold tracking-tight">{t.sessions.title}</h1>
        {roaming && permissions.includes("business.see") && (
          <Link href={organisationPath(lang, id, "sessions/partners")} className={buttonClass("secondary", "sm")}>
            {t.elsewhere.title}
          </Link>
        )}
      </div>
      {sessions.length > 0 ? (
        <Sessions t={t} lang={lang} organisation={id} sessions={sessions} />
      ) : (
        <p className="text-muted">{before ? t.sessions.end : t.sessions.none}</p>
      )}
      <div className="flex flex-wrap gap-3">
        {before && (
          <Link href={path} className={buttonClass("secondary", "sm")}>
            {t.sessions.newest}
          </Link>
        )}
        {sessions.length === PAGE && (
          <Link href={`${path}?before=${sessions[sessions.length - 1].id}`} className={buttonClass("secondary", "sm")}>
            {t.sessions.older}
          </Link>
        )}
      </div>
    </section>
  );
}
