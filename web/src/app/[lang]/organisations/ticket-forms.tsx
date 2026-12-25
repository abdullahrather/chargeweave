"use client";

import { useActionState } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Investigation, Ticket } from "@/lib/api/client";
import type { FormState } from "@/lib/form-state";
import { addTicket, changeTicket } from "@/lib/ticket-actions";
import { KINDS, PRIORITIES, STATES } from "@/lib/ticket-story";
import { Choice, Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";

type Worker = { id: string; name: string };
type Props = { t: Dictionary; lang: Locale; organisation: string };
export type Place = { value: string; name: string };

export function NewTicketForm({ t, lang, organisation, workers, places, place, checklists, draft }: Props & { draft?: Investigation["report"]["ticket"]; workers: Worker[]; places: Place[]; place?: string; checklists: { id: string; name: string }[] }) {
  const [state, action, pending] = useActionState(addTicket, {});
  const w = t.tickets;
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <Field name="title" label={w.name} initial={draft?.title} state={state} />
      {places.length > 1 ? (
        <Pick name="place" label={w.where} state={state} initial={place ?? places[0].value} options={places.map(({ value, name }) => [value, name])} />
      ) : (
        <Hidden place={places[0].value} />
      )}
      <Field name="description" label={w.description} lines={draft ? 8 : 4} optional initial={draft?.description ?? undefined} state={state} />
      <div className="grid gap-4 sm:grid-cols-2">
        <Pick name="kind" label={w.kind} state={state} initial={draft?.kind ?? "repair"} options={KINDS.map((kind) => [kind, w.kinds[kind]])} />
        <PriorityChoice {...{ w, state }} initial={draft?.priority ?? "normal"} />
        <Assignee {...{ w, state, workers }} initial="" />
        <Field name="due_on" label={w.due} type="date" optional state={state} />
      </div>
      {checklists.length > 0 && (
        <Pick
          name="checklist_id"
          label={t.checklists.ofTicket}
          state={state}
          initial=""
          options={[["", t.checklists.noneFor], ...checklists.map(({ id, name }): [string, string] => [id, name])]}
        />
      )}
      <ErrorMessage state={state} />
      <Submit pending={pending}>{w.submit}</Submit>
    </form>
  );
}

/** What is new about it: one entry in its story. */
export function UpdateTicketForm({ t, lang, organisation, workers, ticket }: Props & { workers: Worker[]; ticket: Ticket }) {
  const [state, action, pending] = useActionState(changeTicket, {});
  const w = t.tickets;
  const before = { state: ticket.state, priority: ticket.priority, assigned_to: ticket.assigned_to ?? "", due_on: ticket.due_on ?? "" };
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} ticket={ticket.id} />
      <Before values={before} />
      <Field name="note" label={w.note} lines={3} optional state={state} />
      <Pick name="state" label={w.state} state={state} initial={before.state} options={STATES.map((one) => [one, w.states[one]])} />
      <Assignee {...{ w, state, workers }} initial={before.assigned_to} />
      <PriorityChoice {...{ w, state }} initial={before.priority} />
      <Field name="due_on" label={w.due} type="date" optional initial={before.due_on} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending}>{w.updateSubmit}</Submit>
    </form>
  );
}

export function EditTicketForm({ t, lang, organisation, ticket }: Props & { ticket: Ticket }) {
  const [state, action, pending] = useActionState(changeTicket, {});
  const w = t.tickets;
  const before = { title: ticket.title, description: ticket.description ?? "", kind: ticket.kind };
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} ticket={ticket.id} />
      <Before values={before} />
      <Field name="title" label={w.name} initial={before.title} state={state} />
      <Field name="description" label={w.description} lines={4} optional initial={before.description} state={state} />
      <Pick name="kind" label={w.kind} state={state} initial={before.kind} options={KINDS.map((kind) => [kind, w.kinds[kind]])} />
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {w.save}
      </Submit>
      {state.done && !pending && <Done>{w.saved}</Done>}
    </form>
  );
}

/** What the form showed when it was opened. */
function Before({ values }: { values: Record<string, string> }) {
  return <Hidden {...Object.fromEntries(Object.entries(values).map(([name, value]) => [`was_${name}`, value]))} />;
}

/** A choice that comes back as it was if the form is refused. */
function Pick({ name, label, state, initial, options }: { name: string; label: string; state: FormState; initial: string; options: [value: string, label: string][] }) {
  const value = state.values?.[name] ?? initial;
  return (
    <Choice key={value} name={name} label={label} defaultValue={value}>
      {options.map(([value, label]) => (
        <option key={value} value={value}>
          {label}
        </option>
      ))}
    </Choice>
  );
}

function PriorityChoice({ w, state, initial }: { w: Dictionary["tickets"]; state: FormState; initial: string }) {
  return <Pick name="priority" label={w.priority} state={state} initial={initial} options={PRIORITIES.map((one) => [one, w.priorities[one]])} />;
}

function Assignee({ w, state, workers, initial }: { w: Dictionary["tickets"]; state: FormState; workers: Worker[]; initial: string }) {
  return <Pick name="assigned_to" label={w.assignee} state={state} initial={initial} options={[["", w.nobody], ...workers.map(({ id, name }): [string, string] => [id, name])]} />;
}
