import type { NextRequest } from "next/server";
import { takeSamlAnswer } from "@/lib/sso";

/** Where SAML providers have the browser send their answer. */
export async function POST(request: NextRequest) {
  const form = await request.formData().catch(() => null);
  // 303, so that the browser doesn't send the form once more.
  return new Response(null, { status: 303, headers: { Location: await takeSamlAnswer(form) } });
}
