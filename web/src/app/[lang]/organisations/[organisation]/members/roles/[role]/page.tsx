import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { getOrganisation, listRoles, organisationPath } from "@/lib/organisations";
import { allPermissions, within } from "@/lib/roles";
import { localeOf } from "../../../../../locale";
import { DeleteRoleButton, RoleEditor } from "../../../../role-forms";
import { Back } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/members/roles/[role]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).ownRoles.change };
}

export default async function RolePage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id, role: roleId } = await params;
  const me = await getOrganisation(lang, id);
  if (!me.permissions.includes("members.manage")) notFound();
  const found = (await listRoles(lang, id)).find(({ own_role }) => own_role?.id === roleId);
  if (!found?.own_role || !within(me, found)) notFound();
  const role = { ...found.own_role, permissions: found.permissions };
  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "members/roles")}>{t.ownRoles.title}</Back>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{role.name}</h1>
          <DeleteRoleButton t={t} lang={lang} organisation={id} role={role} />
        </div>
        <p className="text-muted">{t.ownRoles.changeText}</p>
      </div>
      <RoleEditor t={t} lang={lang} organisation={id} role={role} offered={allPermissions(t).filter((permission) => me.permissions.includes(permission))} />
    </div>
  );
}
