"use client";

import { buttonClass } from "../styles";

export function Print({ children }: { children: string }) {
  return (
    <button type="button" onClick={() => window.print()} className={buttonClass("secondary", "sm")}>
      {children}
    </button>
  );
}
