import { fill, getDictionary } from "@/i18n/dictionaries";
import { countAlarms } from "@/lib/alarms";
import { canAsk } from "@/lib/assistant";
import { getOrganisation, listOrganisations, organisationPath, permissionsOf } from "@/lib/organisations";
import { localeOf } from "../../locale";
import { OrganisationSwitch, Tabs } from "../navigation";
import { Palette } from "../palette";

export default async function OrganisationLayout({ children, params }: LayoutProps<"/[lang]/organisations/[organisation]">) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  const [organisation, may, all, alarms, assistant] = await Promise.all([getOrganisation(lang, id), permissionsOf(lang, id), listOrganisations(lang), countAlarms(lang, id), canAsk(lang, id)]);
  const page = (name: string) => organisationPath(lang, organisation.id, name);
  const settings = may("organisation.manage") || may("billing.manage") || may("partners.manage") || may("integrations.manage");
  const tabs = [
    { href: page("stations"), label: t.stations.title, also: page("sites") },
    {
      href: page("alarms"),
      label: t.alarms.title,
      ...(alarms.waiting > 0 && { count: alarms.waiting, countLabel: fill(t.alarms.waiting, { count: String(alarms.waiting) }) }),
    },
    { href: page("tickets"), label: t.tickets.title },
    { href: page("sessions"), label: t.sessions.title },
    { href: page("analytics"), label: t.analytics.title },
    ...(assistant ? [{ href: page("assistant"), label: t.assistant.title }] : []),
    ...(!may("business.see")
      ? []
      : [
          { href: page("vehicles"), label: t.vehicles.title, also: page("departures") },
          { href: page("prices"), label: t.prices.title },
          { href: page("price-lists"), label: t.priceLists.title },
          { href: page("revenue"), label: t.revenue.title },
        ]),
    ...(!may("fleet.manage") ? [] : [{ href: page("cards"), label: t.cards.title }]),
    { href: page("members"), label: t.members.title },
    ...(may("audit.see") ? [{ href: page("history"), label: t.history.title }] : []),
    ...(settings ? [{ href: page("settings"), label: t.settings.title }] : []),
  ];
  const more = [
    { href: page("stations/map"), label: t.map.title },
    { href: page("stations/uptime"), label: t.uptime.title },
    ...(!organisation.roaming || !may("business.see")
      ? []
      : [
          { href: page("sessions/partners"), label: t.elsewhere.title },
          { href: page("sessions/partners/sites"), label: t.elsewhere.sites },
        ]),
    ...(!may("tickets.work") ? [] : [{ href: page("tickets/new"), label: t.tickets.add }]),
    ...(may("firmware.manage") ? [{ href: page("stations/firmware"), label: t.firmware.title }] : []),
    ...(!may("network.manage")
      ? []
      : [
          { href: page("stations/bulk"), label: t.bulk.title },
          { href: page("stations/settings"), label: t.stationSettings.title },
          { href: page("stations/plug-and-charge"), label: t.plugAndCharge.title },
          { href: page("sites/new"), label: t.sites.add },
        ]),
    ...(may("members.manage") ? [{ href: page("members/roles"), label: t.ownRoles.title }] : []),
    ...(may("integrations.manage")
      ? [
          { href: page("settings/api-keys"), label: t.apiKeys.title },
          { href: page("settings/webhooks"), label: t.webhooks.title },
        ]
      : []),
    ...(organisation.role === "owner" ? [{ href: page("settings/sso"), label: t.sso.title }] : []),
    ...(may("partners.manage") ? [{ href: page("settings/roaming"), label: t.roaming.title }] : []),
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
