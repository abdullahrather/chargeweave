"use client";

import { useActionState, useState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Part, PartPlace, TicketPart } from "@/lib/api/client";
import { deletePart, deletePlace, giveBackPart, movePart, savePart, savePlace, usePartOnTicket } from "@/lib/part-actions";
import { Choice, Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";
import { cardClass } from "../styles";
import { Confirm } from "../confirm";

type Props = { t: Dictionary; lang: Locale; organisation: string };

export function PartForm({ t, lang, organisation, part }: Props & { part?: Part }) {
  const [state, action, pending] = useActionState(savePart, {});
  const p = t.parts;
  return (
    <form action={action} noValidate className="flex flex-col gap-5">
      <Hidden lang={lang} organisation={organisation} part={part?.id ?? ""} />
      <Field name="name" label={p.name} state={state} initial={part?.name} />
      <Field name="number" label={p.number} state={state} initial={part?.number ?? ""} optional />
      <Field name="few" label={p.few} hint={p.fewHint} state={state} initial={part?.few?.toString() ?? ""} inputMode="numeric" optional />
      <ErrorMessage state={state} />
      <div>
        <Submit pending={pending} variant={part ? "secondary" : "primary"}>
          {p.save}
        </Submit>
      </div>
      {state.done && <Done>{t.tickets.saved}</Done>}
    </form>
  );
}

export function DeletePartButton({ t, lang, organisation, part }: Props & { part: Part }) {
  const [state, action, pending] = useActionState(deletePart, {});
  const p = t.parts;
  return (
    <Confirm button={p.delete} title={fill(p.deleteTitle, { name: part.name })} text={p.deleteText} cancel={t.members.cancel} state={state}>
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} part={part.id} />
        <Submit pending={pending} variant="danger">
          {p.delete}
        </Submit>
      </form>
    </Confirm>
  );
}

export function AddPlaceForm({ t, lang, organisation }: Props) {
  const [state, action, pending] = useActionState(savePlace, {});
  return (
    <form action={action} noValidate className="flex flex-col gap-3">
      <Hidden lang={lang} organisation={organisation} place="" />
      <Field name="name" label={t.parts.placeName} state={state} />
      <ErrorMessage state={state} />
      <div>
        <Submit pending={pending} variant="secondary">
          {t.parts.addPlace}
        </Submit>
      </div>
    </form>
  );
}

export function PlaceForm({ t, lang, organisation, place }: Props & { place: PartPlace }) {
  const [saved, save, saving] = useActionState(savePlace, {});
  const [deleted, remove, deleting] = useActionState(deletePlace, {});
  const p = t.parts;
  const which = <Hidden lang={lang} organisation={organisation} place={place.id} />;
  return (
    <div className="flex flex-col gap-3">
      <form action={save} noValidate className="flex flex-col gap-3">
        {which}
        <Field name="name" label={p.placeName} state={saved} initial={place.name} />
        <ErrorMessage state={saved} />
        <div>
          <Submit pending={saving} variant="secondary" size="sm" label={fill(p.saveOf, { name: place.name })}>
            {p.renamePlace}
          </Submit>
        </div>
      </form>
      <form action={remove} className="flex flex-col items-start gap-3">
        {which}
        <Submit pending={deleting} variant="danger" size="sm" label={fill(p.deleteOf, { name: place.name })}>
          {p.deletePlace}
        </Submit>
        <ErrorMessage state={deleted} />
      </form>
    </div>
  );
}

const kinds = ["arrived", "moved", "removed", "counted"] as const;

const options = (some: { id: string; name: string }[]) =>
  some.map(({ id, name }) => (
    <option key={id} value={id}>
      {name}
    </option>
  ));

export function MovePartForm({ t, lang, organisation, part, places }: Props & { part: string; places: PartPlace[] }) {
  const [state, action, pending] = useActionState(movePart, {});
  const [kind, setKind] = useState<(typeof kinds)[number]>("arrived");
  const [place, setPlace] = useState(places[0].id);
  const [to, setTo] = useState("");
  const p = t.parts;
  const others = places.filter(({ id }) => id !== place);
  return (
    <form action={action} noValidate className="flex flex-col gap-5">
      <Hidden lang={lang} organisation={organisation} part={part} />
      <Choice name="kind" label={p.what} value={kind} onChange={(event) => setKind(event.target.value as typeof kind)}>
        {kinds
          .filter((one) => one !== "moved" || places.length > 1)
          .map((one) => (
            <option key={one} value={one}>
              {p.kinds[one]}
            </option>
          ))}
      </Choice>
      <Choice name="place" label={kind === "moved" ? p.from : p.place} value={place} onChange={(event) => setPlace(event.target.value)}>
        {options(places)}
      </Choice>
      {kind === "moved" && (
        <Choice name="to" label={p.to} value={others.some(({ id }) => id === to) ? to : others[0]?.id} onChange={(event) => setTo(event.target.value)}>
          {options(others)}
        </Choice>
      )}
      <Field name="count" label={kind === "counted" ? p.countNow : p.count} state={state} inputMode="numeric" />
      <Field name="note" label={p.note} state={state} optional />
      <ErrorMessage state={state} />
      <div>
        <Submit pending={pending}>{p.moveSubmit}</Submit>
      </div>
      {state.done && <Done>{t.tickets.saved}</Done>}
    </form>
  );
}

/** The parts that a ticket used. With `open` more can be added, and some put back. */
export function PartsOfTicket({ ticket, used, parts, places, open, ...props }: Props & { ticket: string; used: TicketPart[]; parts: Part[]; places: PartPlace[]; open: boolean }) {
  return (
    <div className="flex flex-col gap-4">
      {used.length > 0 && (
        <ul className={`${cardClass} divide-y divide-line`}>
          {used.map((line) => (
            <UsedPart key={line.id} {...props} ticket={ticket} line={line} open={open} />
          ))}
        </ul>
      )}
      {open && parts.length > 0 && places.length > 0 && <UsePartForm {...props} ticket={ticket} parts={parts} places={places} />}
    </div>
  );
}

function UsedPart({ t, lang, organisation, ticket, line, open }: Props & { ticket: string; line: TicketPart; open: boolean }) {
  const [state, action, pending] = useActionState(giveBackPart, {});
  const p = t.parts;
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 px-5 py-3">
      <div className="min-w-0 flex-1 basis-56">
        <p className="wrap-anywhere">
          {line.part}
          {line.number && <span className="text-sm text-muted"> · {line.number}</span>}
        </p>
        <p className="text-sm text-muted wrap-anywhere">
          {fill(p.used, { count: String(line.count), place: line.place })}
          {line.by && ` · ${line.by}`}
        </p>
      </div>
      {open && (
        <form action={action} className="flex flex-col items-end gap-2">
          <Hidden lang={lang} organisation={organisation} ticket={ticket} use={line.id} />
          <Submit pending={pending} variant="secondary" size="sm" label={fill(p.giveBackOf, { name: line.part })}>
            {p.giveBack}
          </Submit>
          <ErrorMessage state={state} />
        </form>
      )}
    </li>
  );
}

function UsePartForm({ t, lang, organisation, ticket, parts, places }: Props & { ticket: string; parts: Part[]; places: PartPlace[] }) {
  const [state, action, pending] = useActionState(usePartOnTicket, {});
  // Whoever adds several parts takes them from the same van.
  const [place, setPlace] = useState(places[0].id);
  const p = t.parts;
  return (
    <form action={action} noValidate className="flex flex-col gap-3">
      <Hidden lang={lang} organisation={organisation} ticket={ticket} />
      <div className="grid items-start gap-3 sm:grid-cols-[minmax(0,2fr)_minmax(0,2fr)_minmax(0,1fr)]">
        <Choice name="part" label={p.use}>
          {options(parts)}
        </Choice>
        <Choice name="place" label={p.from} value={place} onChange={(event) => setPlace(event.target.value)}>
          {options(places)}
        </Choice>
        <Field name="count" label={p.count} state={state} initial="1" inputMode="numeric" />
      </div>
      <div>
        <Submit pending={pending} variant="secondary">
          {p.useSubmit}
        </Submit>
      </div>
      <ErrorMessage state={state} />
    </form>
  );
}
