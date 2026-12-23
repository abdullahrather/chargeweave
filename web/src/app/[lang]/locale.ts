import { notFound } from "next/navigation";
import { hasLocale, type Locale } from "@/i18n/locales";

/** The page's locale from its params; other values are not found. */
export async function localeOf(params: Promise<{ lang: string }>): Promise<Locale> {
  const { lang } = await params;
  if (!hasLocale(lang)) notFound();
  return lang;
}

/** One value from the address's query, or an empty text. */
export async function queryValue(
  searchParams: Promise<Record<string, string | string[] | undefined>>,
  name: string,
): Promise<string> {
  const value = (await searchParams)[name];
  return typeof value === "string" ? value : "";
}
