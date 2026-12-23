import type { Metadata } from "next";
import { Suspense } from "react";
import { getDictionary } from "@/i18n/dictionaries";
import { SignInForm } from "../account-forms";
import { localeOf, queryValue } from "../locale";
import { FormPage } from "../ui";

type Props = PageProps<"/[lang]/sign-in">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).signIn.title };
}

// The address may say where to go afterwards, such as back to an invitation. The action checks it.
export default async function SignInPage({ params, searchParams }: Props) {
  const t = getDictionary(await localeOf(params));
  return (
    <FormPage title={t.signIn.title}>
      <Suspense>
        <Form params={params} searchParams={searchParams} />
      </Suspense>
    </FormPage>
  );
}

async function Form({ params, searchParams }: Pick<Props, "params" | "searchParams">) {
  const lang = await localeOf(params);
  return <SignInForm t={getDictionary(lang)} lang={lang} next={await queryValue(searchParams, "next")} />;
}
