import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { getOrganisation, organisationPath } from "@/lib/organisations";
import { getRoaming, listPartners } from "@/lib/roaming";
import { day } from "@/lib/units";
import { localeOf } from "../../../../locale";
import { cardClass } from "../../../../styles";
import { EndPartnerButton, InvitePartnerForm, JoinPartnerForm, RoamingPartyForm } from "../../../roaming-forms";
import { Back } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/settings/roaming">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).roaming.title };
}

const TONES = { connected: "bg-success", invited: "bg-primary", connecting: "bg-primary", ended: "bg-muted" };

export default async function RoamingPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const r = t.roaming;
  const { id, permissions } = await getOrganisation(lang, (await params).organisation);
  if (!permissions.includes("partners.manage")) notFound();
  const [{ available, party }, partners] = await Promise.all([getRoaming(lang, id), listPartners(lang, id)]);
  const heading = "text-lg font-semibold tracking-tight";
  const empty = "rounded-xl border border-dashed border-line px-5 py-4 text-muted";
  const common = { t, lang, organisation: id };
  return (
    <div className="flex max-w-3xl flex-col gap-10">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "settings")}>{t.settings.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{r.title}</h1>
        <p className="max-w-2xl text-muted">{r.intro}</p>
      </div>
      {!available && <p className={empty}>{r.unavailable}</p>}
      {partners.length > 0 && (
        <section className="flex flex-col gap-3">
          <h2 className={heading}>{r.partners}</h2>
          <ul className={`${cardClass} divide-y divide-line`}>
            {partners.map((partner) => (
              <li key={partner.id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 px-5 py-3.5">
                <div className="flex min-w-0 flex-col">
                  <span className="font-medium wrap-anywhere">{partner.name}</span>
                  <span className="flex items-center gap-2 text-sm text-muted">
                    <span aria-hidden className={`size-2 shrink-0 rounded-full ${TONES[partner.state]}`} />
                    {r.states[partner.state]}
                    {partner.state === "connected" && partner.connected_at && ` · ${day(lang, partner.connected_at)} · OCPI ${partner.version}`}
                  </span>
                  {!partner.reachable && <span className="text-sm text-danger">{r.unreachable}</span>}
                  {partner.roles.map((one) => (
                    <span key={`${one.role} ${one.country_code} ${one.party_id}`} className="text-sm text-muted wrap-anywhere">
                      {one.country_code}*{one.party_id} · {{ CPO: r.cpo, EMSP: r.emsp }[one.role] ?? one.role} · {one.name}
                    </span>
                  ))}
                </div>
                {available && <EndPartnerButton {...common} partner={partner} />}
              </li>
            ))}
          </ul>
        </section>
      )}
      {available && (
        <>
          <section className="flex flex-col gap-4">
            <h2 className={heading}>{r.who}</h2>
            <p className="text-muted">{r.whoText}</p>
            <RoamingPartyForm {...common} party={party} />
          </section>
          {party && (
            <div className="grid items-start gap-10 md:grid-cols-2">
              <section className="flex flex-col gap-4">
                <h2 className={heading}>{r.inviteTitle}</h2>
                <p className="text-muted">{r.inviteText}</p>
                <InvitePartnerForm {...common} />
              </section>
              <section className="flex flex-col gap-4">
                <h2 className={heading}>{r.joinTitle}</h2>
                <p className="text-muted">{r.joinText}</p>
                <JoinPartnerForm {...common} />
              </section>
            </div>
          )}
        </>
      )}
    </div>
  );
}
