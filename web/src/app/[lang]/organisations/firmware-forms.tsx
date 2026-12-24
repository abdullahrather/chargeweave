"use client";

import { useActionState, useState } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { changeFirmwareCampaign, startFirmwareCampaign, type FirmwareChange } from "@/lib/firmware-actions";
import { Confirm } from "../confirm";
import { Choice, ErrorMessage, Field, Hidden, Submit } from "../form-parts";

type Props = { t: Dictionary; lang: Locale; organisation: string };

export function StartFirmwareForm({ t, lang, organisation, models, chosen }: Props & { models: { value: string; label: string }[]; chosen: string }) {
  const [state, action, pending] = useActionState(startFirmwareCampaign, {});
  const [model, setModel] = useState(chosen);
  const f = t.firmware;
  return (
    <form action={action} noValidate className="flex flex-col gap-5">
      <Hidden lang={lang} organisation={organisation} />
      <Choice name="model" label={f.model} value={model} onChange={(event) => setModel(event.target.value)}>
        {models.map(({ value, label }) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </Choice>
      <Field name="version" label={f.version} hint={f.versionHint} state={state} />
      <Field name="address" type="url" label={f.address} hint={f.addressHint} state={state} />
      <Field name="waves" label={f.waves} hint={f.wavesHint} state={state} initial="1, 10, 50, 100" />
      <Field name="wait_hours" label={f.waitHours} state={state} initial="24" inputMode="numeric" />
      <Field name="most_failures" label={f.mostFailures} hint={f.mostFailuresHint} state={state} initial="3" inputMode="numeric" />
      <ErrorMessage state={state} />
      <div>
        <Submit pending={pending}>{f.start}</Submit>
      </div>
    </form>
  );
}

export function ChangeFirmwareButton({ t, lang, organisation, campaign, change, main = false }: Props & { campaign: string; change: Exclude<FirmwareChange, "stop">; main?: boolean }) {
  const [state, action, pending] = useActionState(changeFirmwareCampaign, {});
  const label = { pause: t.firmware.pause, go_on: t.firmware.goOn, try_again: t.firmware.tryAgain }[change];
  return (
    <form action={action} className="flex flex-wrap items-center gap-2">
      <Hidden lang={lang} organisation={organisation} campaign={campaign} do={change} />
      <Submit pending={pending} variant={main ? "primary" : "secondary"} size="sm">
        {label}
      </Submit>
      <ErrorMessage state={state} />
    </form>
  );
}

export function StopFirmwareButton({ t, lang, organisation, campaign }: Props & { campaign: string }) {
  const [state, action, pending] = useActionState(changeFirmwareCampaign, {});
  const f = t.firmware;
  return (
    <Confirm button={f.stop} title={f.stopTitle} text={f.stopText} cancel={t.members.cancel} state={state}>
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} campaign={campaign} do="stop" />
        <Submit pending={pending} variant="danger">
          {f.stop}
        </Submit>
      </form>
    </Confirm>
  );
}
