import { getStatement } from "@/lib/ledger";
import { localeOf } from "../../../../../locale";

export async function GET(_: Request, { params }: RouteContext<"/[lang]/organisations/[organisation]/revenue/statements/[statement]">) {
  const { organisation, statement } = await params;
  return getStatement(await localeOf(params), organisation, statement);
}
