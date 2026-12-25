import { getDictionary } from "@/i18n/dictionaries";
import { groups } from "@/lib/contract";
import { localeOf } from "../locale";
import { Navigation } from "./navigation";

export default async function DevelopersLayout({ children, params }: LayoutProps<"/[lang]/developers">) {
  const lang = await localeOf(params);
  const { title } = getDictionary(lang).developers;
  const base = `/${lang}/developers`;
  const links = [{ href: base, label: title }, ...groups.map(({ slug, name }) => ({ href: `${base}/${slug}`, label: name, english: true }))];
  return (
    <div className="mx-auto grid w-full max-w-6xl gap-12 px-6 py-10 lg:grid-cols-[12rem_minmax(0,1fr)]">
      <Navigation label={title} links={links} />
      <div className="min-w-0 animate-enter">{children}</div>
    </div>
  );
}
