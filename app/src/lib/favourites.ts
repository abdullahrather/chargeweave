import { File, Paths } from 'expo-file-system';

import type { SiteDetails } from './api/client';
import { createStore } from './store';

const file = () => new File(Paths.document, 'favourites.json');

/** Sites that somebody wants to find again, as they were seen last. They stay on the phone. */
export const favourites = createStore<SiteDetails[]>(async () => {
  try {
    return JSON.parse(await file().text());
  } catch {
    // None yet.
    return [];
  }
});

function save(sites: SiteDetails[]) {
  favourites.set(sites);
  file().write(JSON.stringify(sites));
}

export async function addFavourite(site: SiteDetails): Promise<void> {
  save([...(await favourites.load()).filter(({ id }) => id !== site.id), site].sort((a, b) => a.name.localeCompare(b.name)));
}

export async function removeFavourite(id: string): Promise<void> {
  save((await favourites.load()).filter((site) => site.id !== id));
}
