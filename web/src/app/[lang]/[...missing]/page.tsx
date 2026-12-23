import { notFound } from "next/navigation";

/** Unknown addresses get the not-found page inside the site's own layout. */
export default function Missing() {
  notFound();
}
