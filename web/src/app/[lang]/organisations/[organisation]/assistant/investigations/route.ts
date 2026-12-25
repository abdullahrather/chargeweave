import { ask } from "@/lib/assistant";

export async function POST(request: Request, { params }: RouteContext<"/[lang]/organisations/[organisation]/assistant/investigations">) {
  const { organisation } = await params;
  return ask("investigations", organisation, request);
}
