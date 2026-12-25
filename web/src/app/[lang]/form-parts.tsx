"use client";

import { useId, useLayoutEffect, useRef, type ComponentProps, type ReactNode } from "react";
import type { FormState } from "@/lib/form-state";
import { buttonClass, inputClass } from "./styles";

export function Field({
  name,
  label,
  type = "text",
  autoComplete = "off",
  hint,
  state,
  initial,
  optional,
  inputMode,
  lines,
  value,
  onChange,
}: {
  name: string;
  label: string;
  type?: string;
  autoComplete?: string;
  hint?: string;
  state: FormState;
  initial?: string;
  optional?: boolean;
  inputMode?: "numeric" | "decimal";
  /** For more than one line of text. */
  lines?: number;
  /** For a field that something else fills in too. */
  value?: string;
  onChange?: (value: string) => void;
}) {
  const id = useId();
  const error = state.fields?.[name];
  const described = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ");
  const shared = { id, name, autoComplete, required: !optional, "aria-invalid": error ? true : undefined, "aria-describedby": described || undefined };
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      {lines ? (
        <textarea {...shared} rows={lines} defaultValue={state.values?.[name] ?? initial} className={`${inputClass} h-auto! py-2.5`} />
      ) : (
        <input
          {...shared}
          type={type}
          inputMode={inputMode}
          {...(value === undefined
            ? { defaultValue: state.values?.[name] ?? initial }
            : { value, onChange: (event) => onChange?.(event.target.value) })}
          className={inputClass}
        />
      )}
      {hint && (
        <p id={`${id}-hint`} className="text-sm text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="animate-enter text-sm text-danger">
          {error}
        </p>
      )}
    </div>
  );
}

export function Choice({ name, label, hint, children, ...props }: { name: string; label: string; hint?: string; children: ReactNode } & ComponentProps<"select">) {
  const id = useId();
  const select = useRef<HTMLSelectElement>(null);
  const { value } = props;
  // React resets a form after each try. A choice that the page itself remembers has to survive that.
  useLayoutEffect(() => {
    if (value === undefined) return;
    for (const option of select.current?.options ?? []) option.defaultSelected = option.value === String(value);
  });
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      <select ref={select} id={id} name={name} aria-describedby={hint ? `${id}-hint` : undefined} className={inputClass} {...props}>
        {children}
      </select>
      {hint && (
        <p id={`${id}-hint`} className="text-sm text-muted">
          {hint}
        </p>
      )}
    </div>
  );
}

export function Hidden(values: Record<string, string>) {
  return Object.entries(values).map(([name, value]) => <input key={name} type="hidden" name={name} value={value} />);
}

export function Submit({
  pending,
  variant,
  size,
  label,
  form,
  children,
}: {
  pending: boolean;
  variant?: "primary" | "secondary" | "danger";
  size?: "md" | "sm";
  label?: string;
  /** The id of its form, if it stands elsewhere. */
  form?: string;
  children: ReactNode;
}) {
  return (
    <button type="submit" form={form} disabled={pending} aria-busy={pending || undefined} aria-label={label} className={buttonClass(variant, size)}>
      {pending && (
        <svg aria-hidden viewBox="0 0 24 24" className="size-4 animate-spin" fill="none" stroke="currentColor" strokeWidth="3">
          <circle cx="12" cy="12" r="9" strokeOpacity="0.3" />
          <path d="M21 12a9 9 0 0 0-9-9" strokeLinecap="round" />
        </svg>
      )}
      {children}
    </button>
  );
}

/** What went wrong with the whole form. Always there, so screen readers notice when it fills. */
export function ErrorMessage({ state }: { state: FormState }) {
  return (
    <p role="alert" className="animate-enter rounded-lg bg-danger-soft px-3 py-2.5 text-sm text-danger empty:hidden">
      {state.error}
    </p>
  );
}

export function Done({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="animate-enter rounded-lg bg-success-soft px-4 py-3 text-success">
      {children}
    </p>
  );
}
