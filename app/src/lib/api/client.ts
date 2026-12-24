import createClient from 'openapi-fetch';

import type { components, paths } from './schema';

/** The Chargeweave API. For a phone, set EXPO_PUBLIC_API_URL to the computer's address. */
export const api = createClient<paths>({
  baseUrl: process.env.EXPO_PUBLIC_API_URL || 'http://localhost:8400',
  // Looked up on each call, so tests can replace fetch.
  fetch: (request) => fetch(request),
});

/** The website, where a guest pays. */
export const webUrl = (process.env.EXPO_PUBLIC_WEB_URL || 'http://localhost:3000').replace(/\/+$/, '');

/** Where the map's background comes from: OpenFreeMap, or a server of one's own with the same files. */
export const mapUrl = (process.env.EXPO_PUBLIC_MAP_URL || 'https://tiles.openfreemap.org').replace(/\/+$/, '');

type Schemas = components['schemas'];
export type Site = Schemas['GuestSite'];
export type Sites = Schemas['GuestSites'];
export type SiteDetails = Schemas['GuestSiteDetails'];
export type Station = Schemas['GuestStation'];
export type PointState = Schemas['PointInList']['state'];
export type Plug = Site['plugs'][number];
export type Prices = Station['prices'];
