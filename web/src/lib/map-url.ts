/** Where the map's background comes from: OpenFreeMap, or a server of one's own with the same files. */
export const mapUrl = (process.env.NEXT_PUBLIC_MAP_URL || "https://tiles.openfreemap.org").replace(/\/+$/, "");
