import { redirect } from "next/navigation";
import { organisationPath } from "@/lib/organisations";
import { localeOf } from "../../locale";

export default async function OrganisationPage({ params }: PageProps<"/[lang]/organisations/[organisation]">) {
  const { organisation } = await params;
  redirect(organisationPath(await localeOf(params), organisation, "stations"));
}
