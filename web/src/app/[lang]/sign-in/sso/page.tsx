import type { Metadata } from "next";
import { Suspense } from "react";
import { getDictionary } from "@/i18n/dictionaries";
import { currentUser } from "@/lib/session";
import { whyAgain } from "@/lib/sso";
import { SsoForm } from "../../account-forms";
import { localeOf, queryValue } from "../../locale";
import { FormPage } from "../../ui";

type Props = PageProps<"/[lang]/sign-in/sso">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).sso.signIn };
}

export default async function SsoPage({ params, searchParams }: Props) {
  const t = getDictionary(await localeOf(params));
  return (
    <FormPage title={t.sso.signIn}>
      <Suspense>
        <Form params={params} searchParams={searchParams} />
      </Suspense>
    </FormPage>
  );
}

async function Form({ params, searchParams }: Pick<Props, "params" | "searchParams">) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const [next, reason, user] = await Promise.all([queryValue(searchParams, "next"), queryValue(searchParams, "reason"), currentUser()]);
  return (
    <>
      <p className="text-muted">{reason === "sso_required" ? t.sso.requiredIntro : t.sso.signInIntro}</p>
      <SsoForm t={t} lang={lang} next={next} email={user?.email ?? ""} reason={whyAgain(t, reason)} />
    </>
  );
}
