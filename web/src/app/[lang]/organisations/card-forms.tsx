"use client";

import { useActionState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Card } from "@/lib/api/client";
import { addCard, blockCard, deleteCard } from "@/lib/card-actions";
import { Confirm } from "../confirm";
import { Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";

type Props = { t: Dictionary; lang: Locale; organisation: string };

export function AddCardForm({ t, lang, organisation, number }: Props & { number?: string }) {
  const [state, action, pending] = useActionState(addCard, {});
  // An added card empties the form for the next one.
  const shown = state.done ? {} : state;
  const c = t.cards;
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <Field name="label" label={c.label} hint={c.labelHint} state={shown} />
      <Field name="number" label={c.number} hint={c.numberHint} initial={state.done ? undefined : number} state={shown} />
      <Field name="expires_at" label={c.expires} type="date" optional state={shown} />
      <ErrorMessage state={state} />
      <Submit pending={pending}>{c.submit}</Submit>
      {state.done && !pending && <Done>{fill(c.added, { label: state.values?.label ?? "" })}</Done>}
    </form>
  );
}

export function BlockCardButton({ t, lang, organisation, card }: Props & { card: Card }) {
  const [state, action, pending] = useActionState(blockCard, {});
  const word = card.blocked ? t.cards.unblock : t.cards.block;
  return (
    <form action={action} className="flex flex-wrap items-center gap-2">
      <Hidden
        lang={lang}
        organisation={organisation}
        card={card.id}
        label={card.label}
        expires_at={card.expires_at ?? ""}
        blocked={card.blocked ? "" : "yes"}
      />
      <Submit pending={pending} variant="secondary" size="sm" label={`${word}: ${card.label}`}>
        {word}
      </Submit>
      <ErrorMessage state={state} />
    </form>
  );
}

export function DeleteCardButton({ t, lang, organisation, card }: Props & { card: Card }) {
  const [state, action, pending] = useActionState(deleteCard, {});
  const c = t.cards;
  return (
    <Confirm
      button={c.remove}
      label={`${c.remove}: ${card.label}`}
      title={fill(c.removeTitle, { label: card.label })}
      text={c.removeText}
      cancel={t.members.cancel}
      state={state}
    >
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} card={card.id} />
        <Submit pending={pending} variant="danger">
          {c.remove}
        </Submit>
      </form>
    </Confirm>
  );
}
