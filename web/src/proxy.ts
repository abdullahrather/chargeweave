import { NextResponse, type NextRequest } from "next/server";
import { locales, pickLocale } from "@/i18n/locales";

// Every page lives under /en or /de. Other paths go to the visitor's language.
export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  if (locales.some((locale) => pathname === `/${locale}` || pathname.startsWith(`/${locale}/`))) {
    return;
  }
  const url = request.nextUrl.clone();
  url.pathname = `/${pickLocale(request.headers.get("accept-language"))}${pathname === "/" ? "" : pathname}`;
  return NextResponse.redirect(url);
}

export const config = {
  // Not for Next's own files or files with an extension, such as /favicon.ico, and not for the
  // addresses of logos and those that identity providers send people back to.
  matcher: ["/((?!_next|logo/|sso/(?:callback|saml)$|.*\\..*).*)"],
};
