import type { Metadata } from "next";
import { getDictionary } from "@/i18n/dictionaries";
import { SignUpForm } from "../account-forms";
import { localeOf } from "../locale";
import { FormPage } from "../ui";

export async function generateMetadata({ params }: PageProps<"/[lang]/sign-up">): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).signUp.title };
}

export default async function SignUpPage({ params }: PageProps<"/[lang]/sign-up">) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  return (
    <FormPage title={t.signUp.title}>
      <SignUpForm t={t} lang={lang} />
    </FormPage>
  );
}
