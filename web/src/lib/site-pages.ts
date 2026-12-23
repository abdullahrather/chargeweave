// The page of all stations shows whole sites, as many as fit.

/** With this many stations the page is full. A larger site has one to itself. */
export const PAGE_STATIONS = 100;
/** What is read for one page may name so many sites. */
export const PAGE_SITES = 100;

/** Puts the sites on pages, in their order. */
export function sitePages<T extends { stations: number }>(sites: T[]): T[][] {
  const pages: T[][] = [];
  let stations = 0;
  for (const site of sites) {
    const page = pages.at(-1);
    if (page && page.length < PAGE_SITES && stations + site.stations <= PAGE_STATIONS) {
      page.push(site);
      stations += site.stations;
    } else {
      pages.push([site]);
      stations = site.stations;
    }
  }
  return pages;
}

/** Where a site is shown with its stations. `stations` is the path of the page. */
export function atSite(stations: string, site: string): string {
  return `${stations}?site=${site}#site-${site}`;
}
