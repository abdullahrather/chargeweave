import { getLogo } from "@/lib/branding";

export async function GET(_: Request, { params }: RouteContext<"/logo/[logo]">) {
  return getLogo((await params).logo);
}
