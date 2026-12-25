import { ask } from "@/lib/assistant";

export async function POST(request: Request, { params }: RouteContext<"/[lang]/organisations/[organisation]/assistant/questions">) {
  const { organisation } = await params;
  return ask("questions", organisation, request);
}
