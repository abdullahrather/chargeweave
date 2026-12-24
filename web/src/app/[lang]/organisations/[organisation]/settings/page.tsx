import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { getAlarmSettings } from "@/lib/alarms";
import { getInvoiceDetails } from "@/lib/ledger";
import { getOrganisation } from "@/lib/organisations";
import { localeOf } from "../../../locale";
import { AlarmRulesForm } from "../../alarm-forms";
import { InvoiceDetailsForm, RenameForm, UnknownCardsForm } from "../../forms";

type Props = PageProps<"/[lang]/organisations/[organisation]/settings">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).settings.title };
}

export default async function SettingsPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const organisation = await getOrganisation(lang, (await params).organisation);
  if (organisation.role !== "owner") notFound();
  return (
    <div className="flex max-w-sm flex-col gap-10">
      <section className="flex flex-col gap-4">
        <h1 className="text-xl font-semibold tracking-tight">{t.settings.title}</h1>
        <RenameForm t={t} lang={lang} organisation={organisation.id} name={organisation.name} />
      </section>
      <section className="flex flex-col gap-4">
        <h2 className="text-lg font-semibold tracking-tight">{t.cards.title}</h2>
        <UnknownCardsForm t={t} lang={lang} organisation={organisation.id} accepted={organisation.accept_unknown_cards} />
      </section>
      <section className="flex flex-col gap-4">
        <h2 className="text-lg font-semibold tracking-tight">{t.invoices.settings}</h2>
        <p className="text-sm text-muted">{t.invoices.settingsText}</p>
        <InvoiceDetailsForm t={t} lang={lang} organisation={organisation.id} details={await getInvoiceDetails(lang, organisation.id)} />
      </section>
      <section className="flex flex-col gap-4">
        <h2 className="text-lg font-semibold tracking-tight">{t.alarms.title}</h2>
        <AlarmRulesForm t={t} lang={lang} organisation={organisation.id} settings={await getAlarmSettings(lang, organisation.id)} />
      </section>
    </div>
  );
}
