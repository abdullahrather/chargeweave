import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { api } from "@/lib/api/client";
import { authorization, currentUser, signInFirst } from "@/lib/session";
import { day } from "@/lib/units";
import { localeOf } from "../locale";
import { DeleteAccount, Passkeys } from "../passkey-forms";
import { buttonClass, linkClass } from "../styles";
import { Loading } from "../ui";

type Props = PageProps<"/[lang]/account">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).account.title };
}

export default async function AccountPage({ params }: Props) {
  const t = getDictionary(await localeOf(params));
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-8 px-6 py-10">
      <Suspense fallback={<Loading label={t.nav.loading} />}>
        <Account params={params} />
      </Suspense>
    </div>
  );
}

async function Account({ params }: Pick<Props, "params">) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const back = `/${lang}/account`;
  const headers = await authorization(lang, back);
  const [user, { data: passkeys, response }] = await Promise.all([currentUser(), api.GET("/me/passkeys", { headers })]);
  if (!user || response.status === 401) signInFirst(lang, back);
  if (!passkeys) throw new Error(`GET /me/passkeys answered ${response.status}`);
  const p = t.passkeys;
  return (
    <>
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-semibold tracking-tight">{t.account.title}</h1>
        <p className="text-muted wrap-anywhere">
          {user.name} · {user.email}
        </p>
        <p className="text-sm">
          <Link href={`/${lang}/forgot-password`} className={linkClass}>
            {t.account.newPassword}
          </Link>
        </p>
      </div>
      <section className="flex flex-col gap-6">
        <div className="flex flex-col gap-1">
          <h2 className="text-xl font-semibold tracking-tight">{p.title}</h2>
          <p className="max-w-2xl text-muted">{p.intro}</p>
        </div>
        <Passkeys
          t={t}
          lang={lang}
          passkeys={passkeys.map(({ id, name, created_at, last_used_at }) => ({
            id,
            name,
            text: [fill(p.since, { day: day(lang, created_at) }), last_used_at ? fill(p.used, { day: day(lang, last_used_at) }) : p.unused].join(" · "),
          }))}
        />
      </section>
      <section className="flex flex-col gap-6">
        <div className="flex flex-col gap-1">
          <h2 className="text-xl font-semibold tracking-tight">{t.yourData.title}</h2>
          <p className="max-w-2xl text-muted">{t.yourData.intro}</p>
        </div>
        <div className="flex flex-wrap gap-3">
          <a href={`/${lang}/account/copy`} download className={buttonClass("secondary")}>
            {t.yourData.copy}
          </a>
          <DeleteAccount t={t} lang={lang} hasPasskey={passkeys.length > 0} />
        </div>
      </section>
    </>
  );
}
