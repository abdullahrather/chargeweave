import type { ReactNode } from "react";
import { initials } from "./styles";
import { Weave } from "./weave";

/** A page with one form in the middle, such as signing in. */
export function FormPage({ title, intro, children }: { title: string; intro?: string; children: ReactNode }) {
  return (
    <div className="grid flex-1 lg:grid-cols-2">
      <div className="ink relative overflow-hidden max-lg:hidden">
        <Weave className="absolute inset-0 size-full" />
      </div>
      <div className="mx-auto flex w-full max-w-sm animate-enter flex-col justify-center gap-6 px-6 py-16 lg:max-w-md">
        <div className="flex flex-col gap-2">
          <h1 className="text-3xl font-semibold tracking-tight text-balance">{title}</h1>
          {intro && <p className="text-muted">{intro}</p>}
        </div>
        {children}
      </div>
    </div>
  );
}

export function Avatar({ name }: { name: string }) {
  return (
    <span aria-hidden className="flex size-10 shrink-0 items-center justify-center rounded-full bg-hover text-sm font-semibold">
      {initials(name)}
    </span>
  );
}

export function Badge({ children }: { children: ReactNode }) {
  return <span className="rounded-full border border-line px-2.5 py-0.5 text-sm text-muted">{children}</span>;
}

/** Shown while a part of a page is on its way. */
export function Loading({ label }: { label: string }) {
  return (
    <div role="status" className="flex flex-col gap-4">
      <span className="sr-only">{label}</span>
      <div className="h-9 w-56 animate-pulse rounded-lg bg-hover" />
      <div className="h-40 animate-pulse rounded-xl bg-hover" />
    </div>
  );
}
