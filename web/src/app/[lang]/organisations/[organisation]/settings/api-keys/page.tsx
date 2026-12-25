import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { getOrganisation, listApiKeys, listRoles, organisationPath } from "@/lib/organisations";
import { roleKey, roleName, roleText, within } from "@/lib/roles";
import { day } from "@/lib/units";
import { LocalTime } from "../../../../local-time";
import { localeOf } from "../../../../locale";
import { cardClass, linkClass } from "../../../../styles";
import { Badge } from "../../../../ui";
import { Copy } from "../../../copy";
import { AddKeyForm, DeleteKeyButton } from "../../../key-forms";
import { Back } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/settings/api-keys">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).apiKeys.title };
}

export default async function ApiKeysPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const k = t.apiKeys;
  const { organisation: id } = await params;
  const me = await getOrganisation(lang, id);
  if (!me.permissions.includes("integrations.manage")) notFound();
  const [keys, all] = await Promise.all([listApiKeys(lang, id), listRoles(lang, id)]);
  const roles = all
    .filter((role) => role.role !== "owner" && within(me, role))
    .map((role) => ({ key: roleKey(role), name: roleName(t, role), text: roleText(t, role) }));
  const common = { t, lang, organisation: id };
  return (
    <div className="flex flex-col gap-10">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "settings")}>{t.settings.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{k.title}</h1>
        <p className="max-w-2xl text-muted">{k.intro}</p>
      </div>
      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="flex min-w-0 flex-col gap-10">
          {keys.length > 0 ? (
            <ul className={`${cardClass} divide-y divide-line`}>
              {keys.map((key) => (
                <li key={key.id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 px-5 py-4">
                  <div className="flex min-w-0 flex-1 basis-56 flex-col gap-0.5">
                    <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
                      <span className="font-medium wrap-anywhere">{key.name}</span>
                      <Badge>{roleName(t, key)}</Badge>
                    </span>
                    <code className="text-sm text-muted">{key.begins}…</code>
                    <span className="text-sm text-muted">
                      {key.expired ? <span className="text-danger">{k.expired}</span> : fill(k.until, { day: day(lang, key.expires_at) })}
                      {" · "}
                      {key.last_used_at ? (
                        <>
                          {k.used} <LocalTime lang={lang} at={key.last_used_at} />
                        </>
                      ) : (
                        k.unused
                      )}
                    </span>
                    <span className="text-sm text-muted wrap-anywhere">{fill(k.by, { name: key.created_by ?? t.history.someone, day: day(lang, key.created_at) })}</span>
                  </div>
                  <DeleteKeyButton {...common} id={key.id} name={key.name} />
                </li>
              ))}
            </ul>
          ) : (
            <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{k.none}</p>
          )}
          <section className="flex flex-col gap-4">
            <h2 className="text-lg font-semibold tracking-tight">{k.use}</h2>
            <p className="text-muted">
              {k.useText}{" "}
              <Link href={`/${lang}/developers`} className={linkClass}>
                {t.developers.title}
              </Link>
            </p>
            <Copy t={t} label={k.header} value="Authorization: Bearer cwk_…" />
            <Copy t={t} label={k.organisation} value={id} />
          </section>
        </div>
        <section className="flex flex-col gap-4">
          <h2 className="text-lg font-semibold tracking-tight">{k.new}</h2>
          <AddKeyForm {...common} roles={roles} />
        </section>
      </div>
    </div>
  );
}
