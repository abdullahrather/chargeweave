/** The code of the station in the address that its sign leads to. Whose website that is doesn't matter. */
export const codeIn = (scanned: string): string | undefined => /^https?:\/\/[^/]+(?:\/(?:en|de))?\/charge\/([\w-]{1,20})\/\d{1,4}\/?$/.exec(scanned)?.[1];
