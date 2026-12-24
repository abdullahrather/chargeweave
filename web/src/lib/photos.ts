import "server-only";
import { api } from "./api/client";
import { sessionToken } from "./session";

export async function getPhoto(organisation: string, ticket: string, photo: string, small: boolean): Promise<Response> {
  const token = await sessionToken();
  if (!token) return new Response(null, { status: 401 });
  const { response } = await api.GET("/organisations/{organisation_id}/tickets/{ticket_id}/photos/{photo_id}", {
    headers: { Authorization: `Bearer ${token}` },
    params: { path: { organisation_id: organisation, ticket_id: ticket, photo_id: photo }, query: { small } },
    parseAs: "stream",
  });
  if (!response.ok) return new Response(null, { status: response.status });
  return new Response(response.body, { headers: { "Content-Type": "image/jpeg", "Cache-Control": response.headers.get("Cache-Control") ?? "no-store" } });
}

/** Passes a photo on to the API. Answers with the code of what is wrong, if anything is. */
export async function addPhoto(organisation: string, ticket: string, photo: string, step: string | null, image: ReadableStream | null): Promise<Response> {
  const token = await sessionToken();
  if (!token) return new Response(null, { status: 401 });
  const { error, response } = await api.PUT("/organisations/{organisation_id}/tickets/{ticket_id}/photos/{photo_id}", {
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "image/jpeg" },
    params: { path: { organisation_id: organisation, ticket_id: ticket, photo_id: photo }, query: { step_id: step } },
    body: "",
    bodySerializer: () => image,
    // Without it, a body can't be passed on while it arrives.
    duplex: "half",
  });
  return response.ok ? new Response(null, { status: 204 }) : Response.json({ code: error?.code }, { status: response.status });
}
