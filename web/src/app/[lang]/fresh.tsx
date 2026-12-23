"use client";

import { Fragment, useEffect, useState, type ReactNode } from "react";

/**
 * Forgets what is in here when the visitor goes to another page. Next.js keeps the page before in
 * the document, hidden, with its forms as they were: a password shown once would still be there.
 */
export function Fresh({ children }: { children: ReactNode }) {
  const [visit, setVisit] = useState(0);
  useEffect(() => () => setVisit((visit) => visit + 1), []);
  return <Fragment key={visit}>{children}</Fragment>;
}
