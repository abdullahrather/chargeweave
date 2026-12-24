import type { ReactNode } from "react";
import type { Tone } from "@/lib/station-state";

export const dots: Record<Tone, string> = {
  free: "bg-success",
  active: "bg-primary",
  busy: "bg-link",
  off: "bg-muted",
  danger: "bg-danger",
};

/** A state in words, with a dot in its colour. */
export function State({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span className="inline-flex items-center gap-2 rounded-full border border-line bg-surface px-2.5 py-0.5 text-sm">
      <span aria-hidden className={`size-2 shrink-0 rounded-full ${dots[tone]}`} />
      {children}
    </span>
  );
}
