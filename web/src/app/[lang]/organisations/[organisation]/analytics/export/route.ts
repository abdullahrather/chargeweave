import { exportUsage } from "@/lib/usage";

/** Passes the file on. The browser can't ask the API itself: it doesn't know the session. */
export async function GET(request: Request, { params }: RouteContext<"/[lang]/organisations/[organisation]/analytics/export">) {
  const { organisation } = await params;
  const asked = new URL(request.url).searchParams;
  return exportUsage(organisation, asked.get("first") ?? "", asked.get("last") ?? "", asked.get("site") ?? undefined);
}
