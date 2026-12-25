import { redirect } from "next/navigation";
import type { NextRequest } from "next/server";
import { finishSignIn } from "@/lib/sso";

/** Where identity providers send people back to. The same for every language, because it is entered there. */
export async function GET(request: NextRequest) {
  redirect(await finishSignIn(request.nextUrl.searchParams));
}
