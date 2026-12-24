"use client";

import { useActionState, useId, useState, type ReactNode } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Battery, Circuit, Station } from "@/lib/api/client";
import { addCircuit, changeCircuit, deleteCircuit, replaceBatteryKey, replaceMeterKey, setBattery, setBuilding, wireStation } from "@/lib/circuit-actions";
import { circuitTree, PHASES, phasesOf } from "@/lib/circuits";
import { Confirm } from "../confirm";
import { Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";
import { inputClass } from "../styles";
import { Copy } from "./copy";

type Props = { t: Dictionary; lang: Locale; organisation: string };
type AtSite = Props & { site: string };
const formClass = "flex flex-col gap-4";

function Choice({ name, label, hint, children, ...props }: { name: string; label: string; hint?: string; children: ReactNode } & React.ComponentProps<"select">) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      <select id={id} name={name} aria-describedby={hint ? `${id}-hint` : undefined} className={inputClass} {...props}>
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

/** In the order of the tree, those further down moved in. */
function CircuitOptions({ circuits }: { circuits: Circuit[] }) {
  return circuitTree(circuits).map(({ circuit, depth }) => (
    <option key={circuit.id} value={circuit.id}>
      {`${"\u2003".repeat(depth)}${circuit.name}`}
    </option>
  ));
}

export function AddCircuitForm({ t, lang, organisation, site, circuits }: AtSite & { circuits: Circuit[] }) {
  const [state, action, pending] = useActionState(addCircuit, {});
  const c = t.circuits;
  return (
    <form action={action} className={formClass} noValidate>
      <Hidden lang={lang} organisation={organisation} site={site} />
      <Field name="name" label={c.name} state={state} />
      <Field name="amps" label={c.amps} hint={c.ampsHint} inputMode="numeric" state={state} />
      {circuits.length > 0 && (
        <Choice key={state.values?.parent} name="parent" label={c.parent} defaultValue={state.values?.parent}>
          <option value="">{c.grid}</option>
          <CircuitOptions circuits={circuits} />
        </Choice>
      )}
      <ErrorMessage state={state} />
      <Submit pending={pending}>{c.add}</Submit>
    </form>
  );
}

export function ChangeCircuit({ t, lang, organisation, site, circuit, battery }: AtSite & { circuit: Circuit; battery?: Battery }) {
  const [state, action, pending] = useActionState(changeCircuit, {});
  const [deleted, remove, removing] = useActionState(deleteCircuit, {});
  const c = t.circuits;
  const hidden = <Hidden lang={lang} organisation={organisation} site={site} circuit={circuit.id} />;
  return (
    <details className="group">
      <summary aria-label={`${c.change}: ${circuit.name}`} className="w-fit cursor-pointer text-sm font-medium text-link underline-offset-4 hover:underline">
        {c.change}
      </summary>
      <div className="mt-4 flex max-w-sm animate-enter flex-col gap-4">
        <form action={action} className={formClass} noValidate>
          {hidden}
          <Field name="name" label={c.name} initial={circuit.name} state={state} />
          <Field name="amps" label={c.amps} inputMode="numeric" initial={String(circuit.amps)} state={state} />
          <ErrorMessage state={state} />
          <Submit pending={pending} variant="secondary">
            {t.sites.save}
          </Submit>
          {state.done && !pending && <Done>{t.sites.saved}</Done>}
        </form>
        <BuildingForm t={t} lang={lang} organisation={organisation} site={site} circuit={circuit} />
        <BatteryForm t={t} lang={lang} organisation={organisation} site={site} circuit={circuit} battery={battery} />
        <Confirm button={c.remove} title={fill(t.sites.removeTitle, { name: circuit.name })} text={c.removeText} cancel={t.members.cancel} state={deleted}>
          <form action={remove}>
            {hidden}
            <Submit pending={removing} variant="danger">
              {c.remove}
            </Submit>
          </form>
        </Confirm>
      </div>
    </details>
  );
}

/** What else hangs on the circuit, and the key for the meter that measures it. */
function BuildingForm({ t, lang, organisation, site, circuit }: AtSite & { circuit: Circuit }) {
  const [state, action, pending] = useActionState(setBuilding, {});
  const [made, makeKey, making] = useActionState(replaceMeterKey, {});
  const c = t.circuits;
  const hidden = <Hidden lang={lang} organisation={organisation} site={site} circuit={circuit.id} />;
  const keyButton = (
    <form action={makeKey}>
      {hidden}
      <Submit pending={making} variant="secondary">
        {c.newKey}
      </Submit>
    </form>
  );
  return (
    <>
      <form action={action} className={formClass} noValidate>
        {hidden}
        <Field name="amps" label={c.buildingAmps} hint={c.buildingAmpsHint} inputMode="numeric" initial={String(circuit.building_amps ?? "")} state={state} />
        <ErrorMessage state={state} />
        <Submit pending={pending} variant="secondary">
          {c.saveBuilding}
        </Submit>
        {state.done && !pending && <Done>{t.sites.saved}</Done>}
      </form>
      {circuit.building_amps !== null && (
        <div className="flex flex-col gap-3">
          <p className="text-sm text-muted">{c.meterText}</p>
          <Copy t={t} label={c.meterAddress} value={`/organisations/${organisation}/circuits/${circuit.id}/measurements`} hint={c.meterAddressHint} />
          {circuit.has_meter ? (
            <Confirm button={c.newKey} title={c.newKeyTitle} text={c.newKeyText} cancel={t.members.cancel} state={made} variant="secondary">
              {keyButton}
            </Confirm>
          ) : (
            <>
              {keyButton}
              <ErrorMessage state={made} />
            </>
          )}
          {made.key && (
            <div className="animate-enter">
              <Copy key={made.key} t={t} label={c.newKeyDone} value={made.key} />
            </div>
          )}
        </div>
      )}
    </>
  );
}

/** A battery on the circuit, and the key for its controller. */
function BatteryForm({ t, lang, organisation, site, circuit, battery }: AtSite & { circuit: Circuit; battery?: Battery }) {
  const [state, action, pending] = useActionState(setBattery, {});
  const [made, makeKey, making] = useActionState(replaceBatteryKey, {});
  const b = t.battery;
  const hidden = <Hidden lang={lang} organisation={organisation} site={site} circuit={circuit.id} />;
  const keyButton = (
    <form action={makeKey}>
      {hidden}
      <Submit pending={making} variant="secondary">
        {b.newKey}
      </Submit>
    </form>
  );
  return (
    <>
      <form action={action} className={formClass} noValidate>
        {hidden}
        <Field name="kwh" label={b.kwh} hint={b.kwhHint} inputMode="numeric" initial={String(battery?.kwh ?? "")} state={state} />
        <Field name="kw" label={b.kw} hint={b.kwHint} inputMode="numeric" initial={String(battery?.kw ?? "")} state={state} />
        <ErrorMessage state={state} />
        <Submit pending={pending} variant="secondary">
          {b.save}
        </Submit>
        {state.done && !pending && <Done>{t.sites.saved}</Done>}
      </form>
      {battery && (
        <div className="flex flex-col gap-3">
          <p className="text-sm text-muted">{b.controllerText}</p>
          <Copy t={t} label={b.address} value={`/organisations/${organisation}/circuits/${circuit.id}/battery/reports`} hint={t.circuits.meterAddressHint} />
          {battery.has_key ? (
            <Confirm button={b.newKey} title={b.newKeyTitle} text={b.newKeyText} cancel={t.members.cancel} state={made} variant="secondary">
              {keyButton}
            </Confirm>
          ) : (
            <>
              {keyButton}
              <ErrorMessage state={made} />
            </>
          )}
          {made.key && (
            <div className="animate-enter">
              <Copy key={made.key} t={t} label={b.newKeyDone} value={made.key} />
            </div>
          )}
        </div>
      )}
    </>
  );
}

export function WiringForm({ t, lang, organisation, station, circuits }: Props & { station: Station; circuits: Circuit[] }) {
  const [state, action, pending] = useActionState(wireStation, {});
  const [circuit, setCircuit] = useState(station.wiring?.circuit_id ?? "");
  const c = t.circuits;
  const phases = state.values?.phases ?? station.wiring?.phases;
  return (
    <form action={action} className={formClass} noValidate>
      <Hidden lang={lang} organisation={organisation} station={station.id} />
      <Choice name="circuit" label={c.circuit} value={circuit} onChange={(event) => setCircuit(event.target.value)}>
        <option value="">{c.none}</option>
        <CircuitOptions circuits={circuits} />
      </Choice>
      {circuit && (
        <>
          <Field name="amps" label={c.stationAmps} hint={c.stationAmpsHint} inputMode="numeric" initial={String(station.wiring?.amps ?? 32)} state={state} />
          <Choice key={phases} name="phases" label={c.phases} hint={c.phasesHint} defaultValue={phases}>
            {PHASES.map((phases) => (
              <option key={phases} value={phases}>
                {phasesOf(phases)}
              </option>
            ))}
          </Choice>
        </>
      )}
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {t.sites.save}
      </Submit>
      {state.done && !pending && <Done>{t.sites.saved}</Done>}
    </form>
  );
}
