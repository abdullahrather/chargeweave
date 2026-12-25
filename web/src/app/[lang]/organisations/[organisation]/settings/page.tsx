import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { getAlarmSettings } from "@/lib/alarms";
import { getAssistant } from "@/lib/assistant";
import { getInvoiceDetails } from "@/lib/ledger";
import { getOrganisation, listPasskeys, organisationPath, permissionsOf } from "@/lib/organisations";
import { localeOf } from "../../../locale";
import { DeleteOrganisation } from "../../../passkey-forms";
import { buttonClass } from "../../../styles";
import { AlarmRulesForm } from "../../alarm-forms";
import { AssistantForm } from "../../assistant-forms";
import { DriversForm, InvoiceDetailsForm, RenameForm, UnknownCardsForm } from "../../forms";

type Props = PageProps<"/[lang]/organisations/[organisation]/settings">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).settings.title };
}

export default async function SettingsPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  const [organisation, may, assistant] = await Promise.all([getOrganisation(lang, id), permissionsOf(lang, id), getAssistant(lang, id)]);
  const [managing, billing, partners, integrations] = [may("organisation.manage"), may("billing.manage"), may("partners.manage"), may("integrations.manage")];
  if (!managing && !billing && !partners && !integrations) notFound();
  return (
    <div className="flex max-w-sm flex-col gap-10">
      <section className="flex flex-col gap-4">
        <h1 className="text-xl font-semibold tracking-tight">{t.settings.title}</h1>
        {managing && <RenameForm t={t} lang={lang} organisation={organisation.id} name={organisation.name} />}
      </section>
      {managing && (
        <section className="flex flex-col gap-4">
          <h2 className="text-lg font-semibold tracking-tight">{t.cards.title}</h2>
          <UnknownCardsForm t={t} lang={lang} organisation={organisation.id} accepted={organisation.accept_unknown_cards} />
        </section>
      )}
      {managing && (
        <section className="flex flex-col gap-4">
          <h2 className="text-lg font-semibold tracking-tight">{t.settings.drivers}</h2>
          <p className="text-sm text-muted">{t.settings.driversText}</p>
          <DriversForm t={t} lang={lang} organisation={organisation.id} after={organisation.forget_drivers_after} />
        </section>
      )}
      {managing && (
        <section className="flex flex-col items-start gap-4">
          <h2 className="text-lg font-semibold tracking-tight">{t.branding.title}</h2>
          <p className="text-sm text-muted">{t.branding.intro}</p>
          <Link href={organisationPath(lang, organisation.id, "settings/branding")} className={buttonClass("secondary")}>
            {t.branding.open}
          </Link>
        </section>
      )}
      {billing && (
        <section className="flex flex-col gap-4">
          <h2 className="text-lg font-semibold tracking-tight">{t.invoices.settings}</h2>
          <p className="text-sm text-muted">{t.invoices.settingsText}</p>
          <InvoiceDetailsForm t={t} lang={lang} organisation={organisation.id} details={await getInvoiceDetails(lang, organisation.id)} />
        </section>
      )}
      {managing && (
        <section className="flex flex-col gap-4">
          <h2 className="text-lg font-semibold tracking-tight">{t.alarms.title}</h2>
          <AlarmRulesForm t={t} lang={lang} organisation={organisation.id} settings={await getAlarmSettings(lang, organisation.id)} />
        </section>
      )}
      {managing && assistant.set_up && (
        <section className="flex flex-col gap-4">
          <h2 className="text-lg font-semibold tracking-tight">{t.assistant.title}</h2>
          <p className="text-sm text-muted">{fill(assistant.on ? t.assistant.settingsOn : t.assistant.settingsOff, { provider: assistant.provider!, model: assistant.model! })}</p>
          <AssistantForm t={t} lang={lang} organisation={organisation.id} on={assistant.on} />
        </section>
      )}
      {organisation.role === "owner" && (
        <section className="flex flex-col items-start gap-4">
          <h2 className="text-lg font-semibold tracking-tight">{t.sso.title}</h2>
          <p className="text-sm text-muted">{t.sso.intro}</p>
          <Link href={organisationPath(lang, organisation.id, "settings/sso")} className={buttonClass("secondary")}>
            {t.sso.open}
          </Link>
        </section>
      )}
      {partners && (
        <section className="flex flex-col items-start gap-4">
          <h2 className="text-lg font-semibold tracking-tight">{t.roaming.title}</h2>
          <p className="text-sm text-muted">{t.roaming.intro}</p>
          <Link href={organisationPath(lang, organisation.id, "settings/roaming")} className={buttonClass("secondary")}>
            {t.roaming.open}
          </Link>
        </section>
      )}
      {integrations && (
        <section className="flex flex-col items-start gap-4">
          <h2 className="text-lg font-semibold tracking-tight">{t.apiKeys.title}</h2>
          <p className="text-sm text-muted">{t.apiKeys.intro}</p>
          <Link href={organisationPath(lang, organisation.id, "settings/api-keys")} className={buttonClass("secondary")}>
            {t.apiKeys.open}
          </Link>
        </section>
      )}
      {integrations && (
        <section className="flex flex-col items-start gap-4">
          <h2 className="text-lg font-semibold tracking-tight">{t.webhooks.title}</h2>
          <p className="text-sm text-muted">{t.webhooks.intro}</p>
          <Link href={organisationPath(lang, organisation.id, "settings/webhooks")} className={buttonClass("secondary")}>
            {t.webhooks.open}
          </Link>
        </section>
      )}
      {organisation.role === "owner" && (
        <section className="flex flex-col gap-4">
          <h2 className="text-lg font-semibold tracking-tight">{t.organisationData.title}</h2>
          <p className="text-sm text-muted">{t.organisationData.intro}</p>
          <div className="flex flex-wrap gap-3">
            <a href={organisationPath(lang, organisation.id, "settings/export")} download className={buttonClass("secondary")}>
              {t.organisationData.export}
            </a>
            <DeleteOrganisation
              t={t}
              lang={lang}
              organisation={organisation.id}
              name={organisation.name}
              hasPasskey={(await listPasskeys(lang, organisationPath(lang, organisation.id, "settings"))).length > 0}
            />
          </div>
        </section>
      )}
    </div>
  );
}
