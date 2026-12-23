import type { Metadata } from "next";
import { Suspense } from "react";
import { getDictionary } from "@/i18n/dictionaries";
import { ResetPasswordForm } from "../account-forms";
import { localeOf, queryValue } from "../locale";
import { FormPage } from "../ui";

type Props = PageProps<"/[lang]/reset-password">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).reset.title };
}

// The link in the email opens this page.
export default async function ResetPasswordPage({ params, searchParams }: Props) {
  const t = getDictionary(await localeOf(params));
  return (
    <FormPage title={t.reset.title} intro={t.reset.intro}>
      <Suspense>
        <Form params={params} searchParams={searchParams} />
      </Suspense>
    </FormPage>
  );
}

async function Form({ params, searchParams }: Pick<Props, "params" | "searchParams">) {
  const lang = await localeOf(params);
  return <ResetPasswordForm t={getDictionary(lang)} lang={lang} token={await queryValue(searchParams, "token")} />;
}
