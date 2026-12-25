import "server-only";
import { notFound } from "next/navigation";
import { cache } from "react";
import { api } from "./api/client";
import { passOn } from "./files";

/** The address that people reach the website at, for what gets printed. */
export function guestAddress(code: string, evse: number): string {
  return `${(process.env.WEB_URL ?? "http://localhost:3000").replace(/\/$/, "")}/charge/${code}/${evse}`;
}

/** Read once for each request. */
export const getGuestPoint = cache(async (code: string, evse: string) => {
  if (!/^\d{1,4}$/.test(evse)) notFound();
  const { data, response } = await api.GET("/guests/points/{code}/{evse}", { params: { path: { code, evse: Number(evse) } } });
  if (response.status === 404 || response.status === 422) notFound();
  if (!data) throw new Error(`The API answered ${response.status}`);
  return data;
});

/** The sites in a section of the map, as JSON. */
export async function findGuestSites(section: URLSearchParams, signal: AbortSignal): Promise<Response> {
  const edge = (name: string) => Number(section.get(name) ?? Number.NaN);
  const query = { south: edge("south"), west: edge("west"), north: edge("north"), east: edge("east") };
  const { data, response } = await api.GET("/guests/sites", { params: { query }, signal });
  if (!data) return new Response(null, { status: response.status });
  return Response.json(data, { headers: { "Cache-Control": "no-store" } });
}

/** Read once for each request. */
export const getGuestSite = cache(async (site: string) => {
  const { data, response } = await api.GET("/guests/sites/{site_id}", { params: { path: { site_id: site } } });
  if (response.status === 404 || response.status === 422) notFound();
  if (!data) throw new Error(`The API answered ${response.status}`);
  return data;
});

/** Read once for each request. */
export const getGuestPayment = cache(async (token: string) => {
  const { data, response } = await api.GET("/guests/payments/{token}", { params: { path: { token } } });
  if (response.status === 404 || response.status === 422) notFound();
  if (!data) throw new Error(`The API answered ${response.status}`);
  return data;
});

export async function getGuestInvoice(token: string, invoice: string): Promise<Response> {
  const path = { token, invoice_id: invoice };
  const { response } = await api.GET("/guests/payments/{token}/invoices/{invoice_id}", { params: { path }, parseAs: "stream" });
  return passOn(response);
}
