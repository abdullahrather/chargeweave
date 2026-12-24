"use client";

import Link from "next/link";
import { useActionState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { endMaintenance, planMaintenance } from "@/lib/maintenance-actions";
import { Confirm } from "../confirm";
import { Choice, ErrorMessage, Field, Hidden, Submit } from "../form-parts";
import { buttonClass } from "../styles";
import type { Place } from "./ticket-forms";

type Props = { t: Dictionary; lang: Locale; organisation: string };

export function PlanMaintenanceForm({ t, lang, organisation, places, place, back }: Props & { places: Place[]; place?: string; back: string }) {
  const [state, action, pending] = useActionState(planMaintenance, {});
  const u = t.uptime;
  const submit = (form: FormData) => {
    for (const name of ["begins", "ends"]) {
      const at = new Date(String(form.get(name)));
      form.set(`${name}_at`, Number.isNaN(at.getTime()) ? "" : at.toISOString());
    }
    action(form);
  };
  return (
    <form action={submit} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <Choice name="place" label={u.where} key={state.values?.place} defaultValue={state.values?.place ?? place ?? places[0].value}>
        {places.map(({ value, name }) => (
          <option key={value} value={value}>
            {name}
          </option>
        ))}
      </Choice>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field name="begins" label={u.begins} hint={u.beginsHint} type="datetime-local" optional state={state} />
        <Field name="ends" label={u.ends} type="datetime-local" state={state} />
      </div>
      <Field name="reason" label={u.reason} hint={u.reasonHint} state={state} />
      <ErrorMessage state={state} />
      <div className="flex flex-wrap gap-3">
        <Submit pending={pending}>{u.plan}</Submit>
        <Link href={back} className={buttonClass("secondary")}>
          {t.members.cancel}
        </Link>
      </div>
    </form>
  );
}

export function EndMaintenanceButton({ t, lang, organisation, maintenance, name, begun }: Props & { maintenance: string; name: string; begun: boolean }) {
  const [state, action, pending] = useActionState(endMaintenance, {});
  const u = t.uptime;
  const button = begun ? u.endNow : u.callOff;
  return (
    <Confirm variant="secondary" button={button} label={`${button}: ${name}`} title={fill(begun ? u.endTitle : u.callOffTitle, { name })} text={begun ? u.endText : u.callOffText} cancel={t.members.cancel} state={state}>
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} maintenance={maintenance} />
        <Submit pending={pending}>{button}</Submit>
      </form>
    </Confirm>
  );
}
