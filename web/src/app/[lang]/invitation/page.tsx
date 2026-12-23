import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { getDictionary } from "@/i18n/dictionaries";
import { currentUser } from "@/lib/session";
import { AcceptInvitationForm } from "../account-forms";
import { localeOf, queryValue } from "../locale";
import { buttonClass } from "../styles";
import { FormPage, Loading } from "../ui";

type Props = PageProps<"/[lang]/invitation">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).invitation.title };
}

// Joining takes a click by the signed-in person the invitation is for.
export default async function InvitationPage({ params, searchParams }: Props) {
  const t = getDictionary(await localeOf(params));
  return (
    <FormPage title={t.invitation.title} intro={t.invitation.intro}>
      <Suspense fallback={<Loading label={t.nav.loading} />}>
        <Invitation params={params} searchParams={searchParams} />
      </Suspense>
    </FormPage>
  );
}

async function Invitation({ params, searchParams }: Pick<Props, "params" | "searchParams">) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const token = await queryValue(searchParams, "token");
  if (await currentUser()) return <AcceptInvitationForm t={t} lang={lang} token={token} />;
  const back = encodeURIComponent(`/${lang}/invitation?token=${encodeURIComponent(token)}`);
  return (
    <div className="flex flex-col gap-6">
      <p>{t.invitation.signedOut}</p>
      <div className="flex flex-wrap gap-3">
        <Link href={`/${lang}/sign-in?next=${back}`} className={buttonClass()}>
          {t.nav.signIn}
        </Link>
        <Link href={`/${lang}/sign-up`} className={buttonClass("secondary")}>
          {t.nav.signUp}
        </Link>
      </div>
    </div>
  );
}
