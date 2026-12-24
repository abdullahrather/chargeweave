"use client";

import { useActionState } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { AlarmSettings } from "@/lib/api/client";
import { emailMeAlarms, setAlarmRules, takeAlarm } from "@/lib/alarm-actions";
import { Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";

type Props = { t: Dictionary; lang: Locale; organisation: string };

export function TakeAlarmButton({ t, lang, organisation, alarm, name }: Props & { alarm: string; name: string }) {
  const [state, action, pending] = useActionState(takeAlarm, {});
  return (
    <form action={action} className="flex flex-wrap items-center gap-2">
      <Hidden lang={lang} organisation={organisation} alarm={alarm} />
      <Submit pending={pending} variant="secondary" size="sm" label={`${t.alarms.take}: ${name}`}>
        {t.alarms.take}
      </Submit>
      <ErrorMessage state={state} />
    </form>
  );
}

export function EmailMeForm({ t, lang, organisation, wanted }: Props & { wanted: boolean }) {
  const [state, action, pending] = useActionState(emailMeAlarms, {});
  return (
    <form action={action} className="flex flex-col items-start gap-3">
      <Hidden lang={lang} organisation={organisation} email_me={wanted ? "" : "yes"} />
      <p className="text-muted">{wanted ? t.alarms.emailsOn : t.alarms.emailsOff}</p>
      <Submit pending={pending} variant="secondary" size="sm">
        {wanted ? t.alarms.turnOff : t.alarms.turnOn}
      </Submit>
      <ErrorMessage state={state} />
    </form>
  );
}

export function AlarmRulesForm({ t, lang, organisation, settings }: Props & { settings: AlarmSettings }) {
  const [state, action, pending] = useActionState(setAlarmRules, {});
  const field = (name: "offline_minutes" | "fault_minutes" | "unused_days" | "at_risk_minutes" | "email_minutes") => (
    <Field name={name} label={t.alarms.rules[name]} inputMode="numeric" initial={settings[name]?.toString() ?? ""} optional state={state} />
  );
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <p className="text-muted">{t.alarms.rulesText}</p>
      {field("offline_minutes")}
      {field("fault_minutes")}
      {field("unused_days")}
      {field("at_risk_minutes")}
      {field("email_minutes")}
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {t.alarms.save}
      </Submit>
      {state.done && !pending && <Done>{t.settings.saved}</Done>}
    </form>
  );
}
