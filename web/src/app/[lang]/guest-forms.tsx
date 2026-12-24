"use client";

import { useActionState } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { payAsGuest, stopAsGuest } from "@/lib/guest-actions";
import { Confirm } from "./confirm";
import { ErrorMessage, Hidden, Submit } from "./form-parts";

export function PayButton({ lang, code, evse, children }: { lang: Locale; code: string; evse: number; children: string }) {
  const [state, action, pending] = useActionState(payAsGuest, {});
  return (
    <form action={action} className="flex flex-col gap-3">
      <Hidden lang={lang} code={code} evse={String(evse)} />
      <Submit pending={pending}>{children}</Submit>
      <ErrorMessage state={state} />
    </form>
  );
}

export function StopButton({ t, lang, token, begun }: { t: Dictionary; lang: Locale; token: string; begun: boolean }) {
  const [state, action, pending] = useActionState(stopAsGuest, {});
  const g = t.guests;
  const button = begun ? g.stop : g.cancel;
  return (
    <Confirm button={button} title={begun ? g.stopTitle : g.cancelTitle} text={begun ? g.stopText : g.cancelText} cancel={g.goOn} state={state} size="md">
      <form action={action}>
        <Hidden lang={lang} token={token} />
        <Submit pending={pending} variant="danger">
          {button}
        </Submit>
      </form>
    </Confirm>
  );
}
