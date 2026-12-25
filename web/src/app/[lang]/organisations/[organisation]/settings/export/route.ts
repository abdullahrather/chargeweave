import { exportOrganisation } from "@/lib/organisations";

export async function GET(_: Request, { params }: RouteContext<"/[lang]/organisations/[organisation]/settings/export">) {
  return exportOrganisation((await params).organisation);
}
