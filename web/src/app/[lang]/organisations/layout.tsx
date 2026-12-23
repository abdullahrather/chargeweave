import { Suspense } from "react";
import { getDictionary } from "@/i18n/dictionaries";
import { localeOf } from "../locale";
import { Loading } from "../ui";

// Everything in here is read per request, for the signed-in person.
export default async function OrganisationsLayout({ children, params }: LayoutProps<"/[lang]/organisations">) {
  const t = getDictionary(await localeOf(params));
  return (
    <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-8 px-6 py-10">
      <Suspense fallback={<Loading label={t.nav.loading} />}>{children}</Suspense>
    </div>
  );
}
