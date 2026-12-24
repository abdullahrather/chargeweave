import { findGuestSites } from "@/lib/guests";

/** What the map shows of the section that is in view. */
export function GET(request: Request) {
  return findGuestSites(new URL(request.url).searchParams, request.signal);
}
