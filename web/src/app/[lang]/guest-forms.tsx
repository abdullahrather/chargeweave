"use client";

import { useActionState } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { emailInvoices, payAsGuest, stopAsGuest } from "@/lib/guest-actions";
import { Confirm } from "./confirm";
import { Done, ErrorMessage, Field, Hidden, Submit } from "./form-parts";

export function PayButton({ t, lang, code, evse, children }: { t: Dictionary; lang: Locale; code: string; evse: number; children: string }) {
  const [state, action, pending] = useActionState(payAsGuest, {});
  return (
    <form action={action} className="flex flex-col gap-3">
      <Hidden lang={lang} code={code} evse={String(evse)} />
      <details open={state.fields ? true : undefined}>
        <summary className="w-fit cursor-pointer text-sm font-medium text-link underline-offset-4 hover:underline">{t.guests.forCompany}</summary>
        <div className="py-3">
          <Field name="bill_to" label={t.guests.billTo} hint={t.guests.billToHint} lines={4} optional state={state} />
        </div>
      </details>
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

export function EmailForm({ t, lang, token }: { t: Dictionary; lang: Locale; token: string }) {
  const [state, action, pending] = useActionState(emailInvoices, {});
  return (
    <form action={action} className="flex flex-col gap-3" noValidate>
      <Hidden lang={lang} token={token} />
      <Field name="email" type="email" autoComplete="email" label={t.fields.email} hint={t.guests.emailHint} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {t.guests.sendInvoice}
      </Submit>
      {state.done && !pending && <Done>{t.guests.sent}</Done>}
    </form>
  );
}
