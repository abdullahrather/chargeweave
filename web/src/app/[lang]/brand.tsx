import { Suspense, type CSSProperties, type ReactNode } from "react";
import { getDictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Brand } from "@/lib/api/client";
import { LanguageLink, LanguageSwitch } from "./header-parts";
import { localeOf } from "./locale";
import { linkClass } from "./styles";
import { Loading } from "./ui";

/** For pages that belong to an organisation: without Chargeweave's header, from the first moment on. */
export async function BrandFrame({ children, params }: { children: ReactNode; params: Promise<{ lang: string }> }) {
  const t = getDictionary(await localeOf(params));
  return (
    <div data-own-header className="flex flex-1 flex-col">
      <Suspense
        fallback={
          <>
            <div className="h-16 border-b border-line" />
            <div className="mx-auto w-full max-w-md px-6 py-8">
              <Loading label={t.nav.loading} />
            </div>
          </>
        }
      >
        {children}
      </Suspense>
    </div>
  );
}

/** The colours of an organisation, for everything in an element with this style. */
export function brandStyle({ colours }: Brand): CSSProperties | undefined {
  if (!colours) return undefined;
  const { fill, on_fill, light, dark } = colours;
  const link = `light-dark(${light}, ${dark})`;
  return {
    "--primary": fill,
    // Away from the text on it, so that it can be read even better.
    "--primary-hover": `color-mix(in oklab, ${fill} 88%, ${on_fill === "#ffffff" ? "black" : "white"})`,
    "--on-primary": on_fill,
    "--link": link,
    "--meter": link,
  } as CSSProperties;
}

/** The logo, or the name as long as there is none. */
export function BrandMark({ brand: { name, logo } }: { brand: Brand }) {
  if (!logo) return <span className="min-w-0 text-lg font-semibold tracking-tight wrap-anywhere">{name}</span>;
  const scale = Math.min(1, 32 / logo.height, 180 / logo.width);
  return (
    // Always on what it can be seen on. The logo itself begins where the texts do.
    <span className={`-ml-2 flex min-w-0 rounded-lg p-2 ${logo.on_dark ? "bg-[#0b1020]" : "bg-(--plate)"}`}>
      {/* eslint-disable-next-line @next/next/no-img-element -- small already */}
      <img src={`/logo/${logo.id}`} alt={name} width={Math.round(logo.width * scale)} height={Math.round(logo.height * scale)} className="h-auto max-w-full" />
    </span>
  );
}

/** A page as the organisation's own: its header, its colours, and who made the software. */
export function Branded({ lang, brand, children }: { lang: Locale; brand: Brand; children: ReactNode }) {
  const other = lang === "de" ? "en" : "de";
  return (
    <div style={brandStyle(brand)} className="flex flex-1 flex-col">
      <header className="border-b border-line">
        <div className="mx-auto flex min-h-16 w-full max-w-md items-center justify-between gap-4 px-6 py-2">
          <BrandMark brand={brand} />
          <Suspense fallback={<LanguageLink other={other} href={`/${other}`} />}>
            <LanguageSwitch lang={lang} />
          </Suspense>
        </div>
      </header>
      <div className="mx-auto flex w-full max-w-md flex-1 flex-col gap-10 px-6 py-8">
        {children}
        <p className="mt-auto text-sm">
          <a href="https://github.com/abdullahrather/chargeweave" className={linkClass}>
            {getDictionary(lang).branding.runsOn}
          </a>
        </p>
      </div>
    </div>
  );
}
