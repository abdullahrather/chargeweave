import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { components } from "@/lib/api/schema";
import { linkClass } from "../styles";

/** The invoices of a payment as files. `path` is where they are, without the invoice. */
export function InvoiceLinks({ t, path, invoices }: { t: Dictionary; path: string; invoices: components["schemas"]["InvoiceOut"][] }) {
  return invoices.map(({ id, number, cancels }) => (
    <a key={id} href={`${path}/${id}`} download className={`${linkClass} text-sm`}>
      {fill(cancels === null ? t.invoices.invoice : t.invoices.cancellation, { number })}
    </a>
  ));
}
