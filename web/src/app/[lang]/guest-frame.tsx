import { Suspense, type ReactNode } from "react";
import { getDictionary } from "@/i18n/dictionaries";
import { localeOf } from "./locale";
import { Loading } from "./ui";

/** A narrow column for pages that are read on a phone, next to the car. */
export async function GuestFrame({ children, params }: { children: ReactNode; params: Promise<{ lang: string }> }) {
  const t = getDictionary(await localeOf(params));
  return (
    <div className="mx-auto flex w-full max-w-md flex-col px-6 py-8">
      <Suspense fallback={<Loading label={t.nav.loading} />}>{children}</Suspense>
    </div>
  );
}
