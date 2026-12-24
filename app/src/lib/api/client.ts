import createClient from 'openapi-fetch';

import type { components, paths } from './schema';

/** Without a signal a phone may wait for an answer much longer than anybody wants to. */
const PATIENCE = 20_000;

async function fetchInTime(request: Request): Promise<Response> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const late = new Promise<never>((_, reject) => {
    timer = setTimeout(() => reject(new Error('The API took too long')), PATIENCE);
  });
  try {
    // Looked up on each call, so tests can replace fetch.
    return await Promise.race([fetch(request), late]);
  } finally {
    clearTimeout(timer);
  }
}

const apiUrl = (process.env.EXPO_PUBLIC_API_URL || 'http://localhost:8400').replace(/\/+$/, '');

/** Where the PDF file of an invoice is. */
export const invoiceUrl = (token: string, invoice: string) => `${apiUrl}/guests/payments/${token}/invoices/${invoice}`;

/** The Chargeweave API. For a phone, set EXPO_PUBLIC_API_URL to the computer's address. */
export const api = createClient<paths>({
  baseUrl: apiUrl,
  fetch: fetchInTime,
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
export type Point = Schemas['GuestPoint'];
export type PointState = Point['state'];
export type Plug = Site['plugs'][number];
export type Prices = Station['prices'];
export type Payment = Schemas['GuestPayment'];
export type Step = Schemas['GuestStep'];
export type Cost = Schemas['CostOut'];
