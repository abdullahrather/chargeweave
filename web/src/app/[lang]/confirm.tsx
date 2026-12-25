"use client";

import { useEffect, useId, useRef, type ReactNode } from "react";
import type { FormState } from "@/lib/form-state";
import { ErrorMessage } from "./form-parts";
import { buttonClass } from "./styles";

/** A button that asks in a dialog before anything happens. */
export function Confirm({
  button,
  label,
  title,
  text,
  cancel,
  state,
  variant = "danger",
  size = "sm",
  disabled,
  fields,
  children,
}: {
  button: string;
  label?: string;
  title: string;
  text: string;
  cancel: string;
  state: FormState;
  variant?: "secondary" | "danger";
  size?: "sm" | "md";
  disabled?: boolean;
  /** What is to be filled in first, above the buttons. */
  fields?: ReactNode;
  children: ReactNode;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    if (state.done) dialog.current?.close();
  }, [state]);
  return (
    <>
      <button type="button" aria-label={label} disabled={disabled} onClick={() => dialog.current?.showModal()} className={buttonClass(variant, size)}>
        {button}
      </button>
      <dialog
        ref={dialog}
        aria-labelledby={`${id}-title`}
        aria-describedby={`${id}-text`}
        className="m-auto w-full max-w-md rounded-xl border border-line bg-surface p-6 text-foreground shadow-lg backdrop:bg-black/50 open:animate-enter max-sm:max-w-[calc(100vw-2rem)]"
      >
        <div className="flex flex-col gap-4">
          <h2 id={`${id}-title`} className="text-xl font-semibold tracking-tight wrap-anywhere">
            {title}
          </h2>
          <p id={`${id}-text`} className="text-muted">
            {text}
          </p>
          {fields}
          <ErrorMessage state={state} />
          <div className="flex flex-wrap justify-end gap-3">
            <button type="button" onClick={() => dialog.current?.close()} className={buttonClass("secondary")}>
              {cancel}
            </button>
            {children}
          </div>
        </div>
      </dialog>
    </>
  );
}
