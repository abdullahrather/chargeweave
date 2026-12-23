import type { Metadata } from "next";
import { getDictionary } from "@/i18n/dictionaries";
import { ForgotPasswordForm } from "../account-forms";
import { localeOf } from "../locale";
import { FormPage } from "../ui";

export async function generateMetadata({ params }: PageProps<"/[lang]/forgot-password">): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).forgot.title };
}

export default async function ForgotPasswordPage({ params }: PageProps<"/[lang]/forgot-password">) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  return (
    <FormPage title={t.forgot.title} intro={t.forgot.intro}>
      <ForgotPasswordForm t={t} lang={lang} />
    </FormPage>
  );
}
