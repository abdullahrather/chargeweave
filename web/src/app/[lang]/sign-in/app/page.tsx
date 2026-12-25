import type { Metadata } from "next";
import { Suspense } from "react";
import { getDictionary } from "@/i18n/dictionaries";
import { localeOf, queryValue } from "../../locale";
import { FormPage } from "../../ui";
import { OpenField } from "./open-field";

type Props = PageProps<"/[lang]/sign-in/app">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).sso.toApp };
}

/** Somebody who began to sign in with their organisation in the technician app is on the way back to it. */
export default async function BackToFieldPage({ params, searchParams }: Props) {
  const t = getDictionary(await localeOf(params));
  return (
    <FormPage title={t.sso.toApp} intro={t.sso.toAppText}>
      <Suspense>
        <Open label={t.sso.toAppButton} searchParams={searchParams} />
      </Suspense>
    </FormPage>
  );
}

async function Open({ label, searchParams }: { label: string; searchParams: Props["searchParams"] }) {
  const [state, code] = await Promise.all([queryValue(searchParams, "state"), queryValue(searchParams, "code")]);
  return <OpenField label={label} href={`chargeweave-field://sign-in?${new URLSearchParams({ state, ...(code && { code }) })}`} />;
}
