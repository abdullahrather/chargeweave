import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { listPartnerSites, SITES_PAGE } from "@/lib/elsewhere";
import { organisationPath } from "@/lib/organisations";
import { localeOf, queryValue } from "../../../../../locale";
import { buttonClass, cardClass, inputClass, linkClass } from "../../../../../styles";
import { Back, State } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/sessions/partners/sites">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).elsewhere.sites };
}

export default async function PartnerSitesPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const e = t.elsewhere;
  const { organisation: id } = await params;
  const search = (await queryValue(searchParams, "search")).slice(0, 100);
  const asked = await queryValue(searchParams, "page");
  const number = /^[1-9]\d{0,3}$/.test(asked) ? Number(asked) : 1;
  const sites = await listPartnerSites(lang, id, { search, offset: (number - 1) * SITES_PAGE });
  const path = organisationPath(lang, id, "sessions/partners/sites");
  const page = (number: number) => `${path}?${new URLSearchParams({ ...(search && { search }), page: String(number) })}`;
  return (
    <section className="flex flex-col gap-5">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "sessions/partners")}>{e.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{e.sites}</h1>
        <p className="max-w-2xl text-muted">{e.sitesIntro}</p>
      </div>
      <form action={path} role="search" className="flex gap-3">
        <input type="search" name="search" defaultValue={search} key={search} aria-label={e.search} placeholder={e.search} maxLength={100} className={inputClass} />
        <button type="submit" className={buttonClass("secondary")}>
          {e.find}
        </button>
      </form>
      {sites.length > 0 ? (
        <ul className={`${cardClass} divide-y divide-line`}>
          {sites.map((site) => {
            const query = new URLSearchParams({ partner: site.partner_id ?? "", country: site.country_code, party: site.party_id, id: site.id });
            return (
              <li key={query.toString()} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 px-5 py-3.5">
                <div className="flex min-w-0 flex-1 basis-56 flex-col wrap-anywhere">
                  <Link href={`${path}/details?${query}`} className={`${linkClass} self-start`}>
                    {site.name ?? site.address}
                  </Link>
                  <span className="text-sm text-muted">{[site.name && site.address, [site.postal_code, site.city].filter(Boolean).join(" ")].filter(Boolean).join(", ")}</span>
                  <span className="text-sm text-muted">{fill(e.of, { partner: site.partner })}</span>
                </div>
                <State tone={site.free > 0 ? "free" : "off"}>{fill(e.free, { free: String(site.free), points: String(site.points) })}</State>
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{search || number > 1 ? e.notFound : e.none}</p>
      )}
      <div className="flex flex-wrap gap-3">
        {search && (
          <Link href={path} className={buttonClass("secondary", "sm")}>
            {e.all}
          </Link>
        )}
        {number > 1 && (
          <Link href={page(number - 1)} className={buttonClass("secondary", "sm")}>
            {e.previous}
          </Link>
        )}
        {sites.length === SITES_PAGE && (
          <Link href={page(number + 1)} className={buttonClass("secondary", "sm")}>
            {e.next}
          </Link>
        )}
      </div>
    </section>
  );
}
