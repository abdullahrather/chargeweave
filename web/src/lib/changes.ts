import "server-only";
import { api } from "./api/client";
import { sessionToken } from "./session";

/** The API's stream of changes in an organisation, until the visitor leaves. */
export async function followChanges(organisation: string, signal: AbortSignal): Promise<Response> {
  const token = await sessionToken();
  if (!token) return new Response(null, { status: 401 });
  const { response } = await api.GET("/organisations/{organisation_id}/changes", {
    headers: { Authorization: `Bearer ${token}` },
    params: { path: { organisation_id: organisation } },
    parseAs: "stream",
    signal,
  });
  if (!response.ok) return new Response(null, { status: response.status });
  return new Response(response.body, {
    headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-store", "X-Accel-Buffering": "no" },
  });
}
