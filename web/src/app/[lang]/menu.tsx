"use client";

import { usePathname } from "next/navigation";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";

/** A button that opens a panel of links. Escape, a click elsewhere and following a link close it. */
export function Menu({ label, button, buttonClass, children }: { label: string; button: ReactNode; buttonClass: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const panel = useId();

  const pathname = usePathname();
  const [shownFor, setShownFor] = useState(pathname);
  if (shownFor !== pathname) {
    setShownFor(pathname);
    setOpen(false);
  }

  useEffect(() => {
    if (!open) return;
    const outside = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      opener.current?.focus();
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);

  return (
    <div
      ref={root}
      // Tabbing out closes it. Not by listening where the focus arrives: React holds that event back
      // while the part of the page around it isn't interactive yet.
      onBlur={(event) => {
        if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
      className="relative"
    >
      <button
        ref={opener}
        type="button"
        aria-label={label}
        aria-expanded={open}
        aria-controls={panel}
        onClick={() => setOpen((o) => !o)}
        className={buttonClass}
      >
        {button}
      </button>
      <div
        id={panel}
        hidden={!open}
        className="absolute top-full z-40 mt-2 w-64 max-w-[calc(100vw-3rem)] animate-enter rounded-xl border border-line bg-surface p-1.5 shadow-lg [[data-side=end]_&]:right-0"
      >
        {children}
      </div>
    </div>
  );
}

export const menuItemClass = "flex w-full items-center rounded-lg px-3 py-2 text-left text-sm hover:bg-hover aria-[current]:font-semibold";
