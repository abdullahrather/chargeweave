import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fill, getDictionary } from "@/i18n/dictionaries";
import type { RoleOut } from "@/lib/api/client";
import { getOrganisation, listRoles, organisationPath } from "@/lib/organisations";
import { allPermissions, roleKey, roleName, within } from "@/lib/roles";
import { localeOf } from "../../../../locale";
import { buttonClass, cardClass } from "../../../../styles";
import { Back } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/members/roles">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).ownRoles.title };
}

export default async function RolesPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const o = t.ownRoles;
  const { organisation: id } = await params;
  const me = await getOrganisation(lang, id);
  if (!me.permissions.includes("members.manage")) notFound();
  const roles = await listRoles(lang, id);
  const page = (name: string) => organisationPath(lang, id, `members${name}`);

  const card = (role: RoleOut) => {
    const name = roleName(t, role);
    const { members, own_role: own, permissions } = role;
    return (
      <li key={roleKey(role)} className={`${cardClass} flex flex-col gap-3 p-5`}>
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <h3 className="font-semibold tracking-tight wrap-anywhere">{name}</h3>
            <p className="text-sm text-muted">{members === 0 ? o.nobody : members === 1 ? o.member : fill(o.members, { count: String(members) })}</p>
          </div>
          {own && within(me, role) && (
            <Link href={page(`/roles/${own.id}`)} aria-label={`${o.change}: ${name}`} className={buttonClass("secondary", "sm")}>
              {o.change}
            </Link>
          )}
        </div>
        {permissions.length > 0 ? (
          <ul className="flex flex-wrap gap-1.5 text-sm">
            {allPermissions(t)
              .filter((permission) => permissions.includes(permission))
              .map((permission) => (
                <li key={permission} className="rounded-md bg-hover px-2 py-0.5">
                  {t.permissions[permission].name}
                </li>
              ))}
          </ul>
        ) : (
          <p className="text-sm text-muted">{o.nothing}</p>
        )}
      </li>
    );
  };

  const own = roles.filter(({ own_role }) => own_role);
  return (
    <div className="flex flex-col gap-10">
      <div className="flex flex-col gap-3">
        <Back href={page("")}>{t.members.title}</Back>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h1 className="text-xl font-semibold tracking-tight">{o.title}</h1>
            <p className="max-w-2xl text-muted">{o.intro}</p>
          </div>
          <Link href={page("/roles/new")} className={buttonClass(own.length > 0 ? "secondary" : "primary", "sm")}>
            {o.add}
          </Link>
        </div>
      </div>
      <section className="flex flex-col gap-4">
        <h2 className="text-lg font-semibold tracking-tight">{o.own}</h2>
        {own.length > 0 ? (
          <ul className="grid items-start gap-4 lg:grid-cols-2">{own.map(card)}</ul>
        ) : (
          <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{o.none}</p>
        )}
      </section>
      <section className="flex flex-col gap-4">
        <h2 className="text-lg font-semibold tracking-tight">{o.usual}</h2>
        <ul className="grid items-start gap-4 lg:grid-cols-2">{roles.filter(({ own_role }) => !own_role).map(card)}</ul>
      </section>
    </div>
  );
}
