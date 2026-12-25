import { api } from "@/lib/api/client";
import { sessionToken } from "@/lib/session";

/** Passes the file on. The browser can't ask the API itself: it doesn't know the session. */
export async function GET() {
  const token = await sessionToken();
  if (!token) return new Response(null, { status: 401 });
  const { data, response } = await api.GET("/me/copy", { headers: { Authorization: `Bearer ${token}` } });
  if (!data) return new Response(null, { status: response.status });
  return new Response(JSON.stringify(data, null, 2), {
    headers: { "Content-Type": "application/json", "Content-Disposition": 'attachment; filename="chargeweave-account.json"', "Cache-Control": "no-store" },
  });
}
