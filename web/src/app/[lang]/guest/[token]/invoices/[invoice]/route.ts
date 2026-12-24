import { getGuestInvoice } from "@/lib/guests";

export async function GET(_: Request, { params }: RouteContext<"/[lang]/guest/[token]/invoices/[invoice]">) {
  const { token, invoice } = await params;
  return getGuestInvoice(token, invoice);
}
