"use client";

import { useActionState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { TicketChecklist, TicketPhoto, TicketStep } from "@/lib/api/client";
import { answerStep, dropChecklist, giveChecklist } from "@/lib/checklist-actions";
import { progressOf } from "@/lib/step-answers";
import { Choice, ErrorMessage, Hidden, Submit } from "../form-parts";
import { cardClass, inputClass } from "../styles";
import { Photos } from "./ticket-photos";

type Props = { t: Dictionary; lang: Locale; organisation: string; ticket: string };

/** A checklist of a ticket. With `open` its steps can be answered. */
export function ChecklistOfTicket({ checklist, photos, open, ...props }: Props & { checklist: TicketChecklist; photos: TicketPhoto[]; open: boolean }) {
  const { t, lang, organisation, ticket } = props;
  const c = t.checklists;
  const [state, action, pending] = useActionState(dropChecklist, {});
  const { all, answered, wrong } = progressOf(checklist.steps);
  const begun = photos.some(({ step_id }) => checklist.steps.some(({ id }) => id === step_id));
  return (
    <section aria-label={checklist.name} className={cardClass}>
      <div className="flex flex-col gap-3 px-5 pt-4 pb-3">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
          <h3 className="font-semibold tracking-tight wrap-anywhere">{checklist.name}</h3>
          <p className="text-sm text-muted">
            {fill(c.progress, { answered: String(answered), all: String(all) })}
            {wrong > 0 && <span className="text-danger"> · {fill(c.found, { count: String(wrong) })}</span>}
          </p>
        </div>
        <div role="progressbar" aria-label={checklist.name} aria-valuemin={0} aria-valuemax={all} aria-valuenow={answered} className="h-1.5 overflow-hidden rounded-full bg-line">
          <div className="h-full rounded-full bg-primary transition-[width] duration-300 motion-reduce:transition-none" style={{ width: `${(100 * answered) / all}%` }} />
        </div>
      </div>
      <ol className="divide-y divide-line border-t border-line">
        {checklist.steps.map((step) => (
          <li key={step.id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 px-5 py-3">
            <div className="min-w-0 flex-1 basis-56">
              <p className="wrap-anywhere">
                {step.text}
                {!step.required && <span className="text-sm text-muted"> · {c.optional}</span>}
              </p>
              {step.answered_by && <p className="text-sm text-muted">{step.answered_by}</p>}
            </div>
            {step.answer !== "photo" && open && <AnswerForm {...props} step={step} />}
            {!open && (step.answer !== "photo" || step.value === null) && <Answered t={t} lang={lang} step={step} />}
            <PhotosOfStep {...props} step={step} open={open} photos={photos.filter(({ step_id }) => step_id === step.id)} />
          </li>
        ))}
      </ol>
      {open && answered === 0 && !begun && (
        <form action={action} className="flex flex-col items-start gap-2 border-t border-line px-5 py-3">
          <Hidden lang={lang} organisation={organisation} ticket={ticket} copy={checklist.id} />
          <Submit pending={pending} variant="secondary" size="sm">
            {c.drop}
          </Submit>
          <ErrorMessage state={state} />
        </form>
      )}
    </section>
  );
}

/** Those it has. More can be added where one was asked for, or where something is wrong. */
function PhotosOfStep({ step, photos, open, ...props }: Props & { step: TicketStep; photos: TicketPhoto[]; open: boolean }) {
  if (photos.length === 0 && !(open && (step.answer === "photo" || step.value === false))) return null;
  return (
    <div className="w-full">
      <Photos {...props} photos={photos} step={step.id} open={open} label={step.text} />
    </div>
  );
}

function Answered({ t, lang, step }: { t: Dictionary; lang: Locale; step: TicketStep }) {
  const c = t.checklists;
  const { value } = step;
  if (value === null) return <p className="text-sm text-muted">{c.unanswered}</p>;
  if (typeof value === "boolean") return <p className={`font-medium ${value ? "text-success" : "text-danger"}`}>{value ? c.fine : c.wrong}</p>;
  return (
    <p className="font-medium whitespace-pre-line wrap-anywhere">
      {typeof value === "number" ? new Intl.NumberFormat(lang, { maximumFractionDigits: 10 }).format(value) : value}
      {step.unit && ` ${step.unit}`}
    </p>
  );
}

const chosen = "h-10 min-w-20 rounded-lg border border-line px-3 text-sm font-medium transition-colors hover:bg-hover disabled:opacity-60";

function AnswerForm({ t, lang, organisation, ticket, step }: Props & { step: TicketStep }) {
  const c = t.checklists;
  const [state, action, pending] = useActionState(answerStep, {});
  const shared = <Hidden lang={lang} organisation={organisation} ticket={ticket} step={step.id} kind={step.answer} />;
  const problem = state.fields?.value ?? state.error;
  const wrong = (
    <p role="alert" className="w-full animate-enter text-sm text-danger empty:hidden">
      {problem}
    </p>
  );
  if (step.answer === "check") {
    // Pressing the chosen answer once more takes it back.
    const button = (value: boolean, label: string, look: string) => (
      <button name="value" value={step.value === value ? "" : String(value)} disabled={pending} aria-pressed={step.value === value} className={`${chosen} ${look}`}>
        {label}
      </button>
    );
    return (
      <form action={action}>
        {shared}
        <div role="group" aria-label={step.text} className="flex flex-wrap gap-2">
          {button(true, c.fine, "aria-pressed:border-success aria-pressed:bg-success-soft aria-pressed:text-success")}
          {button(false, c.wrong, "aria-pressed:border-danger aria-pressed:bg-danger-soft aria-pressed:text-danger")}
          {wrong}
        </div>
      </form>
    );
  }
  const before = step.value === null ? "" : typeof step.value === "number" ? new Intl.NumberFormat(lang, { maximumFractionDigits: 10, useGrouping: false }).format(step.value) : String(step.value);
  const field = { key: before, name: "value", "aria-label": step.text, "aria-invalid": problem ? true : undefined, defaultValue: state.values?.value ?? before };
  return (
    <form action={action} noValidate className={`flex flex-wrap items-center gap-2 ${step.answer === "text" ? "w-full" : ""}`}>
      {shared}
      {step.answer === "text" ? (
        <textarea {...field} key={field.key} rows={2} maxLength={2000} className={`${inputClass} h-auto! py-2`} />
      ) : (
        <input {...field} key={field.key} inputMode="decimal" autoComplete="off" className={`${inputClass} !h-10 !w-28 text-right tabular-nums`} />
      )}
      {step.unit && <span className="text-sm text-muted">{step.unit}</span>}
      <Submit pending={pending} variant="secondary" size="sm" label={fill(c.saveOf, { step: step.text })}>
        {t.tickets.save}
      </Submit>
      {wrong}
    </form>
  );
}

export function GiveChecklistForm({ t, lang, organisation, ticket, checklists }: Props & { checklists: { id: string; name: string }[] }) {
  const [state, action, pending] = useActionState(giveChecklist, {});
  const c = t.checklists;
  return (
    <form action={action} className="flex flex-col gap-3">
      <Hidden lang={lang} organisation={organisation} ticket={ticket} />
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-48 flex-1">
          <Choice name="checklist" label={c.give}>
            {checklists.map(({ id, name }) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </Choice>
        </div>
        <Submit pending={pending} variant="secondary">
          {c.giveSubmit}
        </Submit>
      </div>
      <ErrorMessage state={state} />
    </form>
  );
}
