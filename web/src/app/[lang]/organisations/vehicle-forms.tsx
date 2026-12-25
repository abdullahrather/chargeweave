"use client";

import { useActionState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Site, Vehicle } from "@/lib/api/client";
import { deleteVehicle, saveVehicle } from "@/lib/vehicle-actions";
import { Confirm } from "../confirm";
import { Choice, Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";

type Props = { t: Dictionary; lang: Locale; organisation: string };

/** Changes the vehicle, or adds a new one. */
export function VehicleForm({ t, lang, organisation, sites, vehicle }: Props & { sites: Pick<Site, "id" | "name">[]; vehicle?: Vehicle }) {
  const [state, action, pending] = useActionState(saveVehicle, {});
  // An added vehicle empties the form for the next one.
  const shown = state.done ? {} : state;
  const v = t.vehicles;
  const site = shown.values?.site_id ?? vehicle?.site_id ?? "";
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} vehicle={vehicle?.id ?? ""} />
      <Field name="name" label={v.name} initial={vehicle?.name} state={shown} />
      <Field name="plate" label={v.plate} optional initial={vehicle?.plate ?? undefined} state={shown} />
      <Field name="battery_kwh" label={v.batteryKwh} inputMode="numeric" optional initial={vehicle?.battery_kwh?.toString()} state={shown} />
      <Field name="keeps_percent" label={v.keeps} hint={v.keepsHint} inputMode="numeric" optional initial={vehicle?.keeps_percent?.toString()} state={shown} />
      {sites.length > 0 && (
        <Choice key={site} name="site_id" label={v.site} defaultValue={site}>
          <option value="">{v.noSite}</option>
          {sites.map(({ id, name }) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </Choice>
      )}
      <ErrorMessage state={state} />
      <Submit pending={pending} variant={vehicle ? "secondary" : "primary"}>
        {vehicle ? v.save : v.submit}
      </Submit>
      {state.done && !pending && <Done>{vehicle ? v.saved : fill(v.added, { name: state.values?.name ?? "" })}</Done>}
    </form>
  );
}

export function DeleteVehicleButton({ t, lang, organisation, vehicle }: Props & { vehicle: Vehicle }) {
  const [state, action, pending] = useActionState(deleteVehicle, {});
  const v = t.vehicles;
  return (
    <Confirm button={v.remove} title={fill(v.removeTitle, { name: vehicle.name })} text={v.removeText} cancel={t.members.cancel} state={state}>
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} vehicle={vehicle.id} />
        <Submit pending={pending} variant="danger">
          {v.remove}
        </Submit>
      </form>
    </Confirm>
  );
}
