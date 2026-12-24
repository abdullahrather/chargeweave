import { getInvoice } from "@/lib/ledger";

export async function GET(_: Request, { params }: RouteContext<"/[lang]/organisations/[organisation]/revenue/invoices/[invoice]">) {
  const { organisation, invoice } = await params;
  return getInvoice(organisation, invoice);
}
