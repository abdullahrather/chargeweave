"use client";

import { useActionState } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { turnPlugAndCharge } from "@/lib/plug-and-charge-actions";
import { Confirm } from "../confirm";
import { ErrorMessage, Hidden, Submit } from "../form-parts";

type Props = { t: Dictionary; lang: Locale; organisation: string };

export function TurnOnForm({ t, lang, organisation }: Props) {
  const [state, action, pending] = useActionState(turnPlugAndCharge, {});
  return (
    <form action={action} className="flex flex-col items-start gap-4">
      <Hidden lang={lang} organisation={organisation} to="on" />
      <ErrorMessage state={state} />
      <Submit pending={pending}>{t.plugAndCharge.turnOn}</Submit>
    </form>
  );
}

export function TurnOffButton({ t, lang, organisation }: Props) {
  const [state, action, pending] = useActionState(turnPlugAndCharge, {});
  const p = t.plugAndCharge;
  return (
    <Confirm button={p.turnOff} title={p.turnOffTitle} text={p.turnOffText} cancel={t.members.cancel} state={state}>
      <form action={action}>
        <Hidden lang={lang} organisation={organisation} to="off" />
        <Submit pending={pending} variant="danger">
          {p.turnOff}
        </Submit>
      </form>
    </Confirm>
  );
}
