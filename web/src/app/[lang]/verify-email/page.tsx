import type { Metadata } from "next";
import { Suspense } from "react";
import { getDictionary } from "@/i18n/dictionaries";
import { VerifyEmailForm } from "../account-forms";
import { localeOf, queryValue } from "../locale";
import { FormPage } from "../ui";

type Props = PageProps<"/[lang]/verify-email">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).verify.title };
}

// Confirming takes a click, so mail scanners that open links don't use the link up.
export default async function VerifyEmailPage({ params, searchParams }: Props) {
  const t = getDictionary(await localeOf(params));
  return (
    <FormPage title={t.verify.title} intro={t.verify.intro}>
      <Suspense>
        <Form params={params} searchParams={searchParams} />
      </Suspense>
    </FormPage>
  );
}

async function Form({ params, searchParams }: Pick<Props, "params" | "searchParams">) {
  const lang = await localeOf(params);
  return <VerifyEmailForm t={getDictionary(lang)} lang={lang} token={await queryValue(searchParams, "token")} />;
}
