import "server-only";
import { api } from "./api/client";
import { sessionToken } from "./session";

/** Stations, sites, vehicles and cards with all the words, as JSON. */
export async function search(organisation: string, q: string, signal: AbortSignal): Promise<Response> {
  const token = await sessionToken();
  if (!token) return new Response(null, { status: 401 });
  const { data, response } = await api.GET("/organisations/{organisation_id}/search", {
    headers: { Authorization: `Bearer ${token}` },
    params: { path: { organisation_id: organisation }, query: { q } },
    signal,
  });
  if (!data) return new Response(null, { status: response.status });
  return Response.json(data, { headers: { "Cache-Control": "no-store" } });
}
