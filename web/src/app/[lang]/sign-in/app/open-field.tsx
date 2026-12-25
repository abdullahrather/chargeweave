"use client";

import { useEffect } from "react";
import { buttonClass } from "../../styles";

/** Tries at once. Some browsers only open an app after a tap, so there is a button too. */
export function OpenField({ href, label }: { href: string; label: string }) {
  useEffect(() => {
    window.location.href = href;
  }, [href]);
  return (
    <a href={href} className={buttonClass()}>
      {label}
    </a>
  );
}
