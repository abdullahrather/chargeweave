import { exportUptime } from "@/lib/uptime";

/** Passes the file on. The browser can't ask the API itself: it doesn't know the session. */
export async function GET(request: Request, { params }: RouteContext<"/[lang]/organisations/[organisation]/stations/uptime/export">) {
  const { organisation } = await params;
  const asked = new URL(request.url).searchParams;
  const month = asked.get("month") ?? "";
  if (!/^20\d\d-(0[1-9]|1[0-2])$/.test(month)) return new Response(null, { status: 400 });
  return exportUptime(organisation, month, asked.get("lines") === "downtimes" ? "downtimes" : "points");
}
