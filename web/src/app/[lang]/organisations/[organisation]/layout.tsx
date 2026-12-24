import { fill, getDictionary } from "@/i18n/dictionaries";
import { countAlarms } from "@/lib/alarms";
import { getOrganisation, listOrganisations, organisationPath } from "@/lib/organisations";
import { localeOf } from "../../locale";
import { OrganisationSwitch, Tabs } from "../navigation";
import { Palette } from "../palette";

export default async function OrganisationLayout({ children, params }: LayoutProps<"/[lang]/organisations/[organisation]">) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  const [organisation, all, alarms] = await Promise.all([getOrganisation(lang, id), listOrganisations(lang), countAlarms(lang, id)]);
  const page = (name: string) => organisationPath(lang, organisation.id, name);
  const operator = organisation.role === "owner" || organisation.role === "operator";
  const tabs = [
    { href: page("stations"), label: t.stations.title, also: page("sites") },
    {
      href: page("alarms"),
      label: t.alarms.title,
      ...(alarms.waiting > 0 && { count: alarms.waiting, countLabel: fill(t.alarms.waiting, { count: String(alarms.waiting) }) }),
    },
    { href: page("tickets"), label: t.tickets.title },
    { href: page("sessions"), label: t.sessions.title },
    ...(organisation.role === "technician"
      ? []
      : [
          { href: page("vehicles"), label: t.vehicles.title, also: page("departures") },
          { href: page("prices"), label: t.prices.title },
          { href: page("price-lists"), label: t.priceLists.title },
          { href: page("revenue"), label: t.revenue.title },
        ]),
    ...(!operator ? [] : [{ href: page("cards"), label: t.cards.title }]),
    { href: page("members"), label: t.members.title },
    ...(organisation.role === "owner"
      ? [
          { href: page("history"), label: t.history.title },
          { href: page("settings"), label: t.settings.title },
        ]
      : []),
  ];
  const more = [
    { href: page("stations/map"), label: t.map.title },
    { href: page("stations/uptime"), label: t.uptime.title },
    ...(!organisation.roaming || organisation.role === "technician"
      ? []
      : [
          { href: page("sessions/partners"), label: t.elsewhere.title },
          { href: page("sessions/partners/sites"), label: t.elsewhere.sites },
        ]),
    ...(organisation.role === "viewer" ? [] : [{ href: page("tickets/new"), label: t.tickets.add }]),
    ...(!operator
      ? []
      : [
          { href: page("stations/bulk"), label: t.bulk.title },
          { href: page("stations/firmware"), label: t.firmware.title },
          { href: page("stations/settings"), label: t.stationSettings.title },
          { href: page("sites/new"), label: t.sites.add },
        ]),
    ...(organisation.role === "owner" ? [{ href: page("settings/roaming"), label: t.roaming.title }] : []),
    { href: `/${lang}/organisations`, label: t.organisations.all },
  ];
  return (
    <>
      <div className="flex items-center justify-between gap-4">
        <OrganisationSwitch t={t} lang={lang} current={organisation} all={all} />
        <Palette t={t.search} base={page("")} pages={[...tabs, ...more].map(({ href, label }) => ({ href, label }))} />
      </div>
      <Tabs label={t.nav.main} tabs={tabs} />
      {children}
    </>
  );
}
