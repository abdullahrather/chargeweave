import type { Metadata } from "next";
import Link from "next/link";
import { getDictionary } from "@/i18n/dictionaries";
import { getOrganisation, listInvitations, listMembers, listRoles, organisationPath } from "@/lib/organisations";
import { roleKey, roleName, roleText, within } from "@/lib/roles";
import { currentUser, signInFirst } from "@/lib/session";
import { LocalTime } from "../../../local-time";
import { localeOf } from "../../../locale";
import { buttonClass, cardClass } from "../../../styles";
import { Avatar, Badge } from "../../../ui";
import { InviteForm, RemoveButton, RevokeButton, RoleForm } from "../../forms";

type Props = PageProps<"/[lang]/organisations/[organisation]/members">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).members.title };
}

export default async function MembersPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  const [me, organisation, members] = await Promise.all([currentUser(), getOrganisation(lang, id), listMembers(lang, id)]);
  if (!me) signInFirst(lang, organisationPath(lang, id, "members"));
  const managing = organisation.permissions.includes("members.manage");
  const [invitations, all] = managing ? await Promise.all([listInvitations(lang, id), listRoles(lang, id)]) : [[], []];
  const roles = all.filter((role) => within(organisation, role)).map((role) => ({ key: roleKey(role), name: roleName(t, role), text: roleText(t, role) }));
  const common = { t, lang, organisation: organisation.id };
  return (
    <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <div className="flex min-w-0 flex-col gap-10">
        <section className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <h1 className="text-xl font-semibold tracking-tight">{t.members.title}</h1>
            {managing && (
              <Link href={organisationPath(lang, id, "members/roles")} className={buttonClass("secondary", "sm")}>
                {t.ownRoles.title}
              </Link>
            )}
          </div>
          <ul className={`${cardClass} divide-y divide-line`}>
            {members.map((member) => {
              const self = member.user_id === me.id;
              const changing = managing && within(organisation, member);
              return (
                <li key={member.user_id} className="flex flex-wrap items-center gap-x-6 gap-y-3 px-5 py-4">
                  <div className="flex min-w-0 flex-1 basis-56 items-center gap-4">
                    <Avatar name={member.name} />
                    <div className="min-w-0">
                      <p className="font-medium wrap-anywhere">
                        {member.name}
                        {self && <span className="font-normal text-muted"> ({t.members.you})</span>}
                      </p>
                      <p className="text-sm text-muted wrap-anywhere">{member.email}</p>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-3">
                    {changing ? (
                      <RoleForm {...common} user={member.user_id} name={member.name} role={roleKey(member)} roles={roles} />
                    ) : (
                      <Badge>{roleName(t, member)}</Badge>
                    )}
                    {(changing || self) && <RemoveButton {...common} user={member.user_id} name={member.name} self={self} />}
                  </div>
                </li>
              );
            })}
          </ul>
        </section>
        {invitations.length > 0 && (
          <section className="flex flex-col gap-4">
            <h2 className="text-xl font-semibold tracking-tight">{t.members.pending}</h2>
            <ul className={`${cardClass} divide-y divide-line`}>
              {invitations.map((invitation) => (
                <li key={invitation.id} className="flex flex-wrap items-center gap-x-6 gap-y-3 px-5 py-4">
                  <div className="min-w-0 flex-1 basis-56">
                    <p className="font-medium wrap-anywhere">{invitation.email}</p>
                    <p className="text-sm text-muted">
                      {t.members.until} <LocalTime lang={lang} at={invitation.expires_at} />
                    </p>
                  </div>
                  <Badge>{roleName(t, invitation)}</Badge>
                  {within(organisation, invitation) && <RevokeButton {...common} invitation={invitation.id} email={invitation.email} />}
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
      {managing && (
        <section className="flex flex-col gap-4">
          <h2 className="text-xl font-semibold tracking-tight">{t.members.invite}</h2>
          <InviteForm {...common} roles={roles} />
        </section>
      )}
    </div>
  );
}
