import { getDictionary } from "@/i18n/dictionaries";
import { getOrganisation, listOrganisations, organisationPath } from "@/lib/organisations";
import { localeOf } from "../../locale";
import { OrganisationSwitch, Tabs } from "../navigation";

export default async function OrganisationLayout({ children, params }: LayoutProps<"/[lang]/organisations/[organisation]">) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  const [organisation, all] = await Promise.all([getOrganisation(lang, id), listOrganisations(lang)]);
  const page = (name: string) => organisationPath(lang, organisation.id, name);
  const tabs = [
    { href: page("stations"), label: t.stations.title, also: page("sites") },
    { href: page("sessions"), label: t.sessions.title },
    ...(organisation.role === "viewer" ? [] : [{ href: page("cards"), label: t.cards.title }]),
    { href: page("members"), label: t.members.title },
    ...(organisation.role === "owner"
      ? [
          { href: page("history"), label: t.history.title },
          { href: page("settings"), label: t.settings.title },
        ]
      : []),
  ];
  return (
    <>
      <OrganisationSwitch t={t} lang={lang} current={organisation} all={all} />
      <Tabs label={t.nav.main} tabs={tabs} />
      {children}
    </>
  );
}
