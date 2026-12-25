import Link from "next/link";
import { Fragment } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Field, TypePart } from "@/lib/contract";
import { cardClass, linkClass } from "../styles";

export const repository = "https://github.com/abdullahrather/chargeweave";
export const codeClass = "rounded bg-hover px-1.5 py-0.5 text-sm wrap-anywhere";

/** Some code. Long lines wrap, so nobody has to scroll sideways. */
export function Code({ label, children }: { label: string; children: string }) {
  return (
    <figure className="ink overflow-hidden rounded-xl border border-line">
      <figcaption className="border-b border-line px-4 py-2 text-sm text-muted">{label}</figcaption>
      <pre className="px-4 py-3 text-sm/6 whitespace-pre-wrap wrap-anywhere">
        <code>{children}</code>
      </pre>
    </figure>
  );
}

/** A text of the contract, where code stands between backticks. */
export function ContractText({ children }: { children: string }) {
  return children.split("`").map((part, index) =>
    index % 2 ? (
      <code key={index} className={codeClass}>
        {part}
      </code>
    ) : (
      <Fragment key={index}>{part}</Fragment>
    ),
  );
}

/** Links to the models further down on the same page. */
export function Type({ parts }: { parts: TypePart[] }) {
  return (
    <code className="text-sm wrap-anywhere">
      {parts.map((part, index) =>
        typeof part === "string" ? (
          <Fragment key={index}>{part}</Fragment>
        ) : (
          <Link key={index} href={`#type-${part.model}`} className={linkClass}>
            {part.model}
          </Link>
        ),
      )}
    </code>
  );
}

export function Fields({ t, label, fields }: { t: Dictionary; label: string; fields: Field[] }) {
  return (
    <ul aria-label={label} className={`${cardClass} divide-y divide-line`}>
      {fields.map(({ name, type, required, text, limits }) => (
        <li key={name} className="flex flex-col gap-1 px-4 py-3">
          <span className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <code className="text-sm font-semibold wrap-anywhere">{name}</code>
            <span lang="en">
              <Type parts={type} />
            </span>
            {!required && <span className="text-sm text-muted">{t.developers.optional}</span>}
          </span>
          {(text || limits.length > 0) && (
            <span lang="en" className="text-sm text-muted wrap-anywhere">
              {text && <ContractText>{text}</ContractText>} {limits.length > 0 && `(${limits.join(", ")})`}
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}
