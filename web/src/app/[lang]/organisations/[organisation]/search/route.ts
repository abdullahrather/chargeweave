import { search } from "@/lib/search";

/** Passes on what the API finds. The browser can't ask the API itself: it doesn't know the session. */
export async function GET(request: Request, { params }: RouteContext<"/[lang]/organisations/[organisation]/search">) {
  const { organisation } = await params;
  return search(organisation, new URL(request.url).searchParams.get("q") ?? "", request.signal);
}
