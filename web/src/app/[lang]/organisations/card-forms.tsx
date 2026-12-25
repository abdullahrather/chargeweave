"use client";

import { useActionState, useState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Card, Vehicle } from "@/lib/api/client";
import { addCard, addContract, changeCard, deleteCard, renewContract, type ContractState } from "@/lib/card-actions";
import { Confirm } from "../confirm";
import { Choice, Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";
import { buttonClass, inputClass } from "../styles";

type Props = { t: Dictionary; lang: Locale; organisation: string };

export function AddCardForm({ t, lang, organisation, vehicles, roaming, number, vehicle }: Props & { vehicles: Vehicle[]; roaming: boolean; number?: string; vehicle?: string }) {
  const [state, action, pending] = useActionState(addCard, {});
  // An added card empties the form for the next one.
  const shown = state.done ? {} : state;
  const c = t.cards;
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <Field name="label" label={c.label} hint={c.labelHint} state={shown} />
      <Field name="number" label={c.number} hint={c.numberHint} initial={state.done ? undefined : number} state={shown} />
      {vehicles.length > 0 && (
        <Choice key={state.values?.vehicle_id} name="vehicle_id" label={c.vehicleOptional} defaultValue={shown.values?.vehicle_id ?? vehicle}>
          <option value="">{c.noVehicle}</option>
          <VehicleOptions vehicles={vehicles} />
        </Choice>
      )}
      <Field name="expires_at" label={c.expires} type="date" optional state={shown} />
      {roaming && (
        <label className="flex cursor-pointer items-start gap-3 rounded-lg border border-line p-3 has-checked:border-primary">
          <input key={shown.values?.at_partners} type="checkbox" name="at_partners" value="yes" defaultChecked={shown.values?.at_partners === "yes"} className="mt-1 accent-primary" />
          <span>
            <span className="block font-medium">{c.atPartners}</span>
            <span className="block text-sm text-muted">{c.atPartnersText}</span>
          </span>
        </label>
      )}
      <ErrorMessage state={state} />
      <Submit pending={pending}>{c.submit}</Submit>
      {state.done && !pending && <Done>{fill(c.added, { label: state.values?.label ?? "" })}</Done>}
    </form>
  );
}

export function AddContractForm({ t, lang, organisation, vehicles }: Props & { vehicles: Vehicle[] }) {
  const [state, action, pending] = useActionState(addContract, {});
  const c = t.cards;
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <Field name="label" label={c.label} hint={c.labelHint} state={state} />
      {vehicles.length > 0 && (
        <Choice key={state.values?.vehicle_id} name="vehicle_id" label={c.vehicleOptional} defaultValue={state.values?.vehicle_id}>
          <option value="">{c.noVehicle}</option>
          <VehicleOptions vehicles={vehicles} />
        </Choice>
      )}
      <ErrorMessage state={state} />
      <Submit pending={pending}>{c.contractSubmit}</Submit>
      {state.made && !pending && <ContractFiles t={t} made={state.made} />}
    </form>
  );
}

function ContractFiles({ t, made }: { t: Dictionary; made: NonNullable<ContractState["made"]> }) {
  const c = t.cards;
  const files = [
    { name: `${made.number}.pem`, text: made.certificate, label: c.contractCertificate },
    { name: `${made.number}-key.pem`, text: made.key, label: c.contractKey },
    { name: "contract-root.pem", text: made.root, label: c.contractRoot },
  ];
  return (
    <div className="order-last flex animate-enter basis-full flex-col gap-3 rounded-lg border border-line p-4">
      <Done>{fill(c.contractMade, { label: made.label })}</Done>
      <p className="text-sm text-muted">{c.contractOnce}</p>
      <div className="flex flex-wrap gap-2">
        {files.map(({ name, text, label }) => (
          <a key={name} href={`data:application/x-pem-file,${encodeURIComponent(text)}`} download={name} className={buttonClass("secondary", "sm")}>
            {label}
          </a>
        ))}
      </div>
    </div>
  );
}

export function RenewContractButton({ t, lang, organisation, card }: Props & { card: Card }) {
  const [state, action, pending] = useActionState(renewContract, {});
  const c = t.cards;
  return (
    <>
      <Confirm
        button={c.renew}
        label={`${c.renew}: ${card.label}`}
        title={fill(c.renewTitle, { label: card.label })}
        text={c.renewText}
        cancel={t.members.cancel}
        state={state}
        variant="secondary"
      >
        <form action={action}>
          <Hidden lang={lang} organisation={organisation} card={card.id} />
          <Submit pending={pending}>{c.renew}</Submit>
        </form>
      </Confirm>
      {state.made && !pending && <ContractFiles t={t} made={state.made} />}
    </>
  );
}

/** A change sends all of the card, so here is what stays as it is. */
function kept(card: Card) {
  return {
    card: card.id,
    label: card.label,
    expires_at: card.expires_at ?? "",
    vehicle_id: card.vehicle_id ?? "",
    blocked: card.blocked ? "yes" : "",
    at_partners: card.at_partners ? "yes" : "",
  };
}

function VehicleOptions({ vehicles }: { vehicles: Vehicle[] }) {
  return vehicles.map(({ id, name }) => (
    <option key={id} value={id}>
      {name}
    </option>
  ));
}

/** Choosing a vehicle doesn't change it yet: a button to save it appears. */
export function CardVehicleForm({ t, lang, organisation, card, vehicles }: Props & { card: Card; vehicles: Vehicle[] }) {
  const [state, action, pending] = useActionState(changeCard, {});
  const { vehicle_id: now, ...rest } = kept(card);
  const [chosen, setChosen] = useState(now);
  const c = t.cards;
  return (
    <form action={action} className="flex min-w-0 flex-wrap items-center gap-2">
      <Hidden lang={lang} organisation={organisation} {...rest} />
      <select
        name="vehicle_id"
        aria-label={fill(c.vehicleOf, { label: card.label })}
        value={chosen}
        onChange={(event) => setChosen(event.target.value)}
        className={`${inputClass} !h-9 !w-auto max-w-full text-sm`}
      >
        <option value="">{c.noVehicle}</option>
        <VehicleOptions vehicles={vehicles} />
      </select>
      {chosen !== now && (
        <Submit pending={pending} size="sm" label={`${t.settings.save}: ${card.label}`}>
          {t.settings.save}
        </Submit>
      )}
      <span role="status" className="text-sm text-success empty:hidden">
        {state.done && chosen === now ? t.settings.saved : ""}
      </span>
      <ErrorMessage state={state} />
    </form>
  );
}

export function BlockCardButton({ t, lang, organisation, card }: Props & { card: Card }) {
  const [state, action, pending] = useActionState(changeCard, {});
  const word = card.blocked ? t.cards.unblock : t.cards.block;
  return (
    <form action={action} className="flex flex-wrap items-center gap-2">
      <Hidden lang={lang} organisation={organisation} {...kept(card)} blocked={card.blocked ? "" : "yes"} />
      <Submit pending={pending} variant="secondary" size="sm" label={`${word}: ${card.label}`}>
        {word}
      </Submit>
      <ErrorMessage state={state} />
    </form>
  );
}

export function CardAtPartnersButton({ t, lang, organisation, card }: Props & { card: Card }) {
  const [state, action, pending] = useActionState(changeCard, {});
  const word = card.at_partners ? t.cards.onlyHere : t.cards.allowAtPartners;
  return (
    <form action={action} className="flex flex-wrap items-center gap-2">
      <Hidden lang={lang} organisation={organisation} {...kept(card)} at_partners={card.at_partners ? "" : "yes"} />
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
