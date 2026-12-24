"use client";

import Link from "next/link";
import { startTransition, useActionState, useId, useRef, useState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Checklist, ChecklistStep } from "@/lib/api/client";
import { deleteChecklist, saveChecklist } from "@/lib/checklist-actions";
import { Confirm } from "../confirm";
import { ErrorMessage, Hidden, Submit } from "../form-parts";
import { buttonClass, cardClass, inputClass } from "../styles";

const ANSWERS: ChecklistStep["answer"][] = ["check", "number", "text", "photo"];
const MOST = 100;

type Props = { t: Dictionary; lang: Locale; organisation: string };
type Draft = { key: number; text: string; answer: ChecklistStep["answer"]; unit: string; required: boolean };

const empty = (key: number): Draft => ({ key, text: "", answer: "check", unit: "", required: true });

export function ChecklistEditor({ t, lang, organisation, checklist, back }: Props & { checklist?: Checklist; back: string }) {
  const c = t.checklists;
  const [state, action, pending] = useActionState(saveChecklist, {});
  const [name, setName] = useState(checklist?.name ?? "");
  const [steps, setSteps] = useState<Draft[]>(() => checklist?.steps.map((step, key) => ({ ...step, key, unit: step.unit ?? "" })) ?? [empty(0)]);
  // Nobody wants to hear what is missing before they have finished.
  const [asked, setAsked] = useState(false);
  const next = useRef(steps.length);
  const id = useId();
  const change = (key: number, part: Partial<Draft>) => setSteps((steps) => steps.map((step) => (step.key === key ? { ...step, ...part } : step)));
  const swap = (at: number) => setSteps(steps.with(at, steps[at + 1]).with(at + 1, steps[at]));
  const nameless = asked && !name.trim();
  const incomplete = !name.trim() || steps.length === 0 || steps.some((step) => !step.text.trim());
  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        setAsked(true);
        if (incomplete) return;
        const sent = steps.map(({ text, answer, unit, required }) => ({ text, answer, unit: (answer === "number" && unit.trim()) || null, required }));
        startTransition(() => action({ lang, organisation, checklist: checklist?.id, name, steps: sent }));
      }}
      className="flex flex-col gap-6"
    >
      <div className="flex flex-col gap-1.5">
        <label htmlFor={`${id}-name`} className="text-sm font-medium">
          {c.name}
        </label>
        <input
          id={`${id}-name`}
          value={name}
          onChange={(event) => setName(event.target.value)}
          maxLength={100}
          autoComplete="off"
          aria-invalid={nameless || undefined}
          className={inputClass}
        />
      </div>
      <fieldset className="flex flex-col gap-3">
        <legend className="mb-1 font-semibold tracking-tight">{c.steps}</legend>
        <ol className="flex flex-col gap-3">
          {steps.map((step, at) => {
            const number = String(at + 1);
            const named = (label: string) => fill(c.ofStep, { label, number });
            return (
              <li key={step.key} className={`${cardClass} flex animate-enter flex-col gap-3 p-4`}>
                <div className="flex items-center gap-3">
                  <span aria-hidden className="w-5 shrink-0 text-right text-sm text-muted tabular-nums">
                    {number}
                  </span>
                  <input
                    aria-label={named(c.step)}
                    aria-invalid={(asked && !step.text.trim()) || undefined}
                    value={step.text}
                    onChange={(event) => change(step.key, { text: event.target.value })}
                    // A step that was just added is what is typed next.
                    autoFocus={step.key >= (checklist?.steps.length ?? 1)}
                    placeholder={c.example}
                    maxLength={300}
                    autoComplete="off"
                    className={`${inputClass} min-w-0`}
                  />
                </div>
                <div className="flex flex-wrap items-center gap-3 pl-8 text-sm">
                  <select
                    aria-label={named(c.answer)}
                    value={step.answer}
                    onChange={(event) => change(step.key, { answer: event.target.value as Draft["answer"] })}
                    className={`${inputClass} !h-9 !w-auto`}
                  >
                    {ANSWERS.map((answer) => (
                      <option key={answer} value={answer}>
                        {c.answers[answer]}
                      </option>
                    ))}
                  </select>
                  {step.answer === "number" && (
                    <input
                      aria-label={named(c.unit)}
                      value={step.unit}
                      onChange={(event) => change(step.key, { unit: event.target.value })}
                      placeholder={c.unit}
                      maxLength={20}
                      autoComplete="off"
                      className={`${inputClass} !h-9 !w-24`}
                    />
                  )}
                  <label className="flex items-center gap-2">
                    <input type="checkbox" checked={step.required} onChange={() => change(step.key, { required: !step.required })} className="size-4 accent-primary" />
                    {c.required}
                  </label>
                  <span className="ml-auto flex gap-2">
                    <button type="button" disabled={at === 0} onClick={() => swap(at - 1)} aria-label={fill(c.up, { number })} className={buttonClass("secondary", "sm")}>
                      ↑
                    </button>
                    <button type="button" disabled={at === steps.length - 1} onClick={() => swap(at)} aria-label={fill(c.down, { number })} className={buttonClass("secondary", "sm")}>
                      ↓
                    </button>
                    <button type="button" onClick={() => setSteps(steps.toSpliced(at, 1))} aria-label={fill(c.removeStep, { number })} className={buttonClass("secondary", "sm")}>
                      {c.remove}
                    </button>
                  </span>
                </div>
              </li>
            );
          })}
        </ol>
        {steps.length < MOST && (
          <button type="button" onClick={() => setSteps([...steps, empty(next.current++)])} className={`${buttonClass("secondary", "sm")} self-start`}>
            {c.addStep}
          </button>
        )}
      </fieldset>
      <ErrorMessage state={asked && incomplete ? { error: c.incomplete } : state.fields ? { error: c.incomplete } : state} />
      <div className="flex flex-wrap gap-3">
        <Submit pending={pending}>{c.save}</Submit>
        <Link href={back} className={buttonClass("secondary")}>
          {t.members.cancel}
        </Link>
      </div>
    </form>
  );
}

export function DeleteChecklistButton({ t, lang, organisation, checklist }: Props & { checklist: Checklist }) {
  const [state, action, pending] = useActionState(deleteChecklist, {});
  const c = t.checklists;
  return (
    <Confirm button={c.delete} title={fill(c.deleteTitle, { name: checklist.name })} text={c.deleteText} cancel={t.members.cancel} state={state}>
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} checklist={checklist.id} />
        <Submit pending={pending} variant="danger">
          {c.delete}
        </Submit>
      </form>
    </Confirm>
  );
}
