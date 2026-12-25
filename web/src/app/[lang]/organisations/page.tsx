import type { Metadata } from "next";
import Link from "next/link";
import { getDictionary } from "@/i18n/dictionaries";
import { listOrganisations, organisationPath } from "@/lib/organisations";
import { roleName } from "@/lib/roles";
import { localeOf } from "../locale";
import { cardClass } from "../styles";
import { Avatar, Badge } from "../ui";
import { CreateOrganisationForm } from "./forms";

type Props = PageProps<"/[lang]/organisations">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).organisations.title };
}

export default async function OrganisationsPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const list = await listOrganisations(lang);
  return (
    <>
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-semibold tracking-tight">{t.organisations.title}</h1>
        <p className="text-muted">{list.length > 0 ? t.organisations.intro : t.organisations.none}</p>
      </div>
      {list.length > 0 && (
        <ul className={`${cardClass} divide-y divide-line overflow-hidden`}>
          {list.map((organisation) => (
            <li key={organisation.id}>
              <Link
                href={organisationPath(lang, organisation.id, "stations")}
                className="flex items-center gap-4 px-5 py-4 -outline-offset-2 transition-colors hover:bg-hover"
              >
                <Avatar name={organisation.name} />
                <span className="min-w-0 flex-1 font-medium wrap-anywhere">{organisation.name}</span>
                {organisation.needs_sso && <span className="text-sm text-muted max-sm:sr-only">{t.sso.needed}</span>}
                <Badge>{roleName(t, organisation)}</Badge>
              </Link>
            </li>
          ))}
        </ul>
      )}
      <section className="flex max-w-sm flex-col gap-4">
        <h2 className="text-xl font-semibold tracking-tight">{t.organisations.create}</h2>
        <CreateOrganisationForm t={t} lang={lang} />
      </section>
    </>
  );
}
