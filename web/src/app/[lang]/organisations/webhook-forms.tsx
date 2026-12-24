"use client";

import { useActionState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { EventType, Webhook } from "@/lib/api/client";
import type { FormState } from "@/lib/form-state";
import { addWebhook, changeWebhook, deleteWebhook, pauseWebhook, sendToWebhook } from "@/lib/webhook-actions";
import { Confirm } from "../confirm";
import { Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";
import { Copy } from "./copy";

type Props = { t: Dictionary; lang: Locale; organisation: string };

function Fields({ t, state, webhook }: { t: Dictionary; state: FormState; webhook?: Webhook }) {
  const w = t.webhooks;
  const events = state.values?.events?.split(" ") ?? webhook?.events ?? [];
  return (
    <>
      <Field name="url" label={w.url} hint={w.urlHint} initial={webhook?.url} state={state} />
      <fieldset className="flex flex-col gap-1" aria-describedby={state.fields?.events ? "events-error" : undefined}>
        <legend className="mb-2 text-sm font-medium">{w.events}</legend>
        {(Object.keys(w.eventNames) as EventType[]).map((event) => (
          <label key={event} className="flex cursor-pointer items-start gap-3 rounded-lg px-2 py-1.5 hover:bg-hover">
            <input
              key={state.values?.events}
              type="checkbox"
              name="events"
              value={event}
              defaultChecked={events.includes(event)}
              className="mt-1 accent-primary"
            />
            <span>
              <span className="block">{w.eventNames[event]}</span>
              <code className="block text-xs text-muted">{event}</code>
            </span>
          </label>
        ))}
        {state.fields?.events && (
          <p id="events-error" className="text-sm text-danger">
            {w.noEvents}
          </p>
        )}
      </fieldset>
      <ErrorMessage state={state} />
    </>
  );
}

export function AddWebhookForm({ t, lang, organisation }: Props) {
  const [state, action, pending] = useActionState(addWebhook, {});
  const w = t.webhooks;
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} />
      <Fields t={t} state={state} />
      <Submit pending={pending}>{w.add}</Submit>
      {state.made && !pending && (
        <div className="animate-enter rounded-lg border border-line p-4">
          <Copy key={state.made.secret} t={t} label={fill(w.secret, { url: state.made.url })} value={state.made.secret} hint={w.once} />
        </div>
      )}
    </form>
  );
}

type OfWebhook = Props & { webhook: Webhook };

export function ChangeWebhookForm({ t, lang, organisation, webhook }: OfWebhook) {
  const [state, action, pending] = useActionState(changeWebhook, {});
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} webhook={webhook.id} />
      <Fields t={t} state={state} webhook={webhook} />
      <Submit pending={pending}>{t.webhooks.save}</Submit>
      {state.done && !pending && <Done>{t.webhooks.saved}</Done>}
    </form>
  );
}

/** Try it, pause it or let it go on, and delete it. */
export function WebhookButtons({ t, lang, organisation, webhook }: OfWebhook) {
  const [tried, tryIt, trying] = useActionState(sendToWebhook, {});
  const [paused, pause, pausing] = useActionState(pauseWebhook, {});
  const [deleted, remove, removing] = useActionState(deleteWebhook, {});
  const w = t.webhooks;
  const ids = <Hidden lang={lang} organisation={organisation} webhook={webhook.id} />;
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-3">
        {!webhook.paused && (
          <form action={tryIt}>
            {ids}
            <Submit pending={trying} variant="secondary" size="sm">
              {w.test}
            </Submit>
          </form>
        )}
        <form action={pause}>
          {ids}
          <input type="hidden" name="paused" value={webhook.paused ? "no" : "yes"} />
          <Submit pending={pausing} variant={webhook.paused ? "primary" : "secondary"} size="sm">
            {webhook.paused ? w.goOn : w.pause}
          </Submit>
        </form>
        <Confirm button={w.remove} title={w.removeTitle} text={w.removeText} cancel={t.members.cancel} state={deleted}>
          <form action={remove}>
            {ids}
            <Submit pending={removing} variant="danger">
              {w.remove}
            </Submit>
          </form>
        </Confirm>
      </div>
      <ErrorMessage state={tried.error ? tried : paused} />
    </div>
  );
}

export function SendAgainButton({ t, lang, organisation, webhook, delivery, what }: Props & { webhook: string; delivery: string; what: string }) {
  const [state, action, pending] = useActionState(sendToWebhook, {});
  return (
    <form action={action} className="flex flex-col items-end gap-2">
      <Hidden lang={lang} organisation={organisation} webhook={webhook} delivery={delivery} />
      <Submit pending={pending} variant="secondary" size="sm" label={`${t.webhooks.again}: ${what}`}>
        {t.webhooks.again}
      </Submit>
      <ErrorMessage state={state} />
    </form>
  );
}
