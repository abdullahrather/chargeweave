import type { NextRequest } from "next/server";
import { isTooLarge } from "@/lib/files";
import { takeSamlAnswer } from "@/lib/sso";

// The API takes a million characters, and a form writes some of them as three.
const MOST_BYTES = 1_500_000;

/** Where SAML providers have the browser send their answer. */
export async function POST(request: NextRequest) {
  if (isTooLarge(request, MOST_BYTES)) return new Response(null, { status: 413 });
  const form = await request.formData().catch(() => null);
  // 303, so that the browser doesn't send the form once more.
  return new Response(null, { status: 303, headers: { Location: await takeSamlAnswer(form) } });
}
