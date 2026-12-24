"use client";

import { useActionState, useState } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Site, Wish } from "@/lib/api/client";
import { writeCents } from "@/lib/cents";
import { setGuests, setStay, setTariff, setWish } from "@/lib/circuit-actions";
import { nextTime, timeHere } from "@/lib/next-time";
import { Done, ErrorMessage, Field, Hidden, Submit } from "../form-parts";

type Props = { t: Dictionary; lang: Locale; organisation: string };

export function StayForm({ t, lang, organisation, site, stay }: Props & { site: string; stay: Site["stay"] }) {
  const [state, action, pending] = useActionState(setStay, {});
  const s = t.stays;
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} site={site} />
      <Field name="hours" label={s.hours} hint={s.hoursHint} inputMode="numeric" optional initial={String(stay?.hours ?? "")} state={state} />
      <Field name="kwh" label={s.kwh} hint={s.kwhHint} inputMode="numeric" optional initial={String(stay?.kwh ?? "")} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {s.save}
      </Submit>
      {state.done && !pending && <Done>{t.sites.saved}</Done>}
    </form>
  );
}

export function TariffForm({ t, lang, organisation, site, tariff }: Props & { site: string; tariff: NonNullable<Site["tariff"]> }) {
  const [state, action, pending] = useActionState(setTariff, {});
  const s = t.solar;
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} site={site} />
      <Field name="on_top" label={s.onTop} hint={s.onTopHint} inputMode="decimal" initial={writeCents(lang, tariff.on_top)} state={state} />
      <Field name="fed_in" label={s.fedIn} hint={s.fedInHint} inputMode="decimal" initial={writeCents(lang, tariff.fed_in)} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {s.save}
      </Submit>
      {state.done && !pending && <Done>{t.sites.saved}</Done>}
    </form>
  );
}

export function GuestsForm({ t, lang, organisation, site, reserve }: Props & { site: string; reserve: number | null }) {
  const [state, action, pending] = useActionState(setGuests, {});
  const g = t.guests;
  return (
    <form action={action} className="flex flex-col gap-4" noValidate>
      <Hidden lang={lang} organisation={organisation} site={site} />
      <Field name="reserve" label={g.reserve} hint={g.reserveHint} inputMode="numeric" optional initial={String(reserve ?? "")} state={state} />
      <ErrorMessage state={state} />
      <Submit pending={pending} variant="secondary">
        {t.stays.save}
      </Submit>
      {state.done && !pending && <Done>{t.sites.saved}</Done>}
    </form>
  );
}

/** What one driver wants instead. */
export function WishForm({ t, lang, organisation, session, wish }: Props & { session: string; wish: Wish | null }) {
  const [state, action, pending] = useActionState(setWish, {});
  const [open, setOpen] = useState(false);
  const s = t.stays;
  // The API speaks of the moment, not of the time on a clock.
  const { leaves_at, ...fields } = state.fields ?? {};
  const shown = { ...state, ...(state.fields && { fields: leaves_at ? { ...fields, time: leaves_at } : fields }) };
  return (
    <details className="group" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="w-fit cursor-pointer text-sm font-medium text-link underline-offset-4 hover:underline">{s.change}</summary>
      {open && (
        <div className="mt-4 flex animate-enter flex-col gap-4">
          <form
            action={(form) => {
              // Only the browser knows the driver's time zone.
              form.set("leaves_at", nextTime(String(form.get("time")), new Date())?.toISOString() ?? "");
              action(form);
            }}
            className="flex flex-col gap-4"
            noValidate
          >
            <Hidden lang={lang} organisation={organisation} session={session} />
            <Field name="time" type="time" label={s.time} hint={s.timeHint} initial={wish ? timeHere(new Date(wish.leaves_at)) : ""} state={shown} />
            <Field name="kwh" label={s.wanted} hint={s.wantedHint} inputMode="numeric" initial={String(wish?.kwh ?? "")} state={shown} />
            <ErrorMessage state={state} />
            <Submit pending={pending} variant="secondary">
              {s.save}
            </Submit>
            {state.done && !pending && <Done>{t.sites.saved}</Done>}
          </form>
          {wish && wish.source === "hand" && (
            <form action={action}>
              <Hidden lang={lang} organisation={organisation} session={session} usual="yes" />
              <Submit pending={pending} variant="secondary" size="sm">
                {s.asUsual}
              </Submit>
            </form>
          )}
        </div>
      )}
    </details>
  );
}
