"use client";

import { useState } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import { buttonClass } from "../styles";

/** Something to type into a charger, with a button to copy it. */
export function Copy({ t, label, value, hint }: { t: Dictionary; label: string; value: string; hint?: string }) {
  const [copied, setCopied] = useState(false);
  const text = copied ? t.stations.copied : t.stations.copy;
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-sm font-medium">{label}</span>
      <div className="flex items-start gap-2">
        <code className="min-h-9 min-w-0 flex-1 rounded-lg bg-hover px-3 py-2 text-sm wrap-anywhere">{value}</code>
        <button
          type="button"
          aria-label={`${text}: ${label}`}
          onClick={async () => {
            await navigator.clipboard.writeText(value);
            setCopied(true);
          }}
          className={buttonClass("secondary", "sm")}
        >
          {text}
        </button>
      </div>
      {hint && <p className="text-sm text-muted">{hint}</p>}
      <span role="status" className="sr-only">
        {copied ? t.stations.copied : ""}
      </span>
    </div>
  );
}
