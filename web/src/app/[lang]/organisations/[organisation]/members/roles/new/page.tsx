import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { getOrganisation, organisationPath } from "@/lib/organisations";
import { allPermissions } from "@/lib/roles";
import { localeOf } from "../../../../../locale";
import { RoleEditor } from "../../../../role-forms";
import { Back } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/members/roles/new">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).ownRoles.add };
}

export default async function NewRolePage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  const { permissions } = await getOrganisation(lang, id);
  if (!permissions.includes("members.manage")) notFound();
  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "members/roles")}>{t.ownRoles.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{t.ownRoles.add}</h1>
        <p className="text-muted">{t.ownRoles.addText}</p>
      </div>
      <RoleEditor t={t} lang={lang} organisation={id} offered={allPermissions(t).filter((permission) => permissions.includes(permission))} />
    </div>
  );
}
