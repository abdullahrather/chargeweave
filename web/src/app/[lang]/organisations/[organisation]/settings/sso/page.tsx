import type { Metadata } from "next";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { getOrganisation, getSso, listRoles, organisationPath } from "@/lib/organisations";
import { roleKey, roleName, roleText } from "@/lib/roles";
import { currentUser } from "@/lib/session";
import { day } from "@/lib/units";
import { localeOf } from "../../../../locale";
import { cardClass } from "../../../../styles";
import { Copy } from "../../../copy";
import { AddDomainForm, Domain, EndSsoButton, ProviderForm, RequireSsoForm, TrySsoForm } from "../../../sso-forms";
import { Back } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/settings/sso">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).sso.title };
}

export default async function SsoSettingsPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const s = t.sso;
  const { id, role } = await getOrganisation(lang, (await params).organisation);
  if (role !== "owner") notFound();
  const [sso, all, user] = await Promise.all([getSso(lang, id), listRoles(lang, id), currentUser()]);
  const { provider, domains, required, left_out } = sso;
  const common = { t, lang, organisation: id };
  const roles = all.filter((one) => one.role !== "owner").map((one) => ({ key: roleKey(one), name: roleName(t, one), text: roleText(t, one) }));
  const proven = domains.some((domain) => domain.proven_at);
  return (
    <div className="flex max-w-3xl flex-col gap-10">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "settings")}>{t.settings.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{s.title}</h1>
        <p className="max-w-2xl text-muted">{s.intro}</p>
      </div>
      {!sso.available && !provider ? (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{t.conflicts.no_sso}</p>
      ) : (
        <>
          <Part title={s.domains} text={s.domainsText}>
            {domains.length > 0 ? (
              <ul className={`${cardClass} divide-y divide-line`}>
                {domains.map((domain) => (
                  <Domain key={domain.id} {...common} domain={domain} />
                ))}
              </ul>
            ) : (
              <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{s.noDomains}</p>
            )}
            <AddDomainForm {...common} />
          </Part>
          <Part title={s.provider} text={s.providerText}>
            <div className="max-w-lg">
              <Copy t={t} label={s.redirect} value={sso.redirect_url} hint={s.redirectHint} />
            </div>
            <ProviderForm {...common} provider={provider} roles={roles} />
          </Part>
          {provider && (
            <Part title={s.tryIt} text={provider.worked_at ? fill(s.worked, { day: day(lang, provider.worked_at) }) : proven ? s.tryItText : s.needsDomain}>
              {proven && user && <TrySsoForm t={t} lang={lang} email={user.email} next={organisationPath(lang, id, "settings/sso")} />}
            </Part>
          )}
          {provider?.worked_at && (
            <Part title={s.required} text={s.requiredText}>
              <p className="font-medium">{required ? s.isOn : s.isOff}</p>
              {left_out.length > 0 && (
                <div className="flex flex-col gap-2">
                  <p>{s.leftOut}</p>
                  <ul className="list-disc pl-5">
                    {left_out.map((email) => (
                      <li key={email} className="wrap-anywhere">
                        {email}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              <RequireSsoForm {...common} required={required} />
            </Part>
          )}
          {provider && (
            <div>
              <EndSsoButton {...common} />
            </div>
          )}
        </>
      )}
    </div>
  );
}

function Part({ title, text, children }: { title: string; text: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-5">
      <div className="flex flex-col gap-1">
        <h2 className="text-lg font-semibold tracking-tight">{title}</h2>
        <p className="max-w-2xl text-sm text-muted">{text}</p>
      </div>
      {children}
    </section>
  );
}
