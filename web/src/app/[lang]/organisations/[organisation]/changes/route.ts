import { followChanges } from "@/lib/changes";

/** Passes on what the API tells of changes. The browser can't ask the API itself: it doesn't know the session. */
export async function GET(request: Request, { params }: RouteContext<"/[lang]/organisations/[organisation]/changes">) {
  const { organisation } = await params;
  return followChanges(organisation, request.signal);
}
