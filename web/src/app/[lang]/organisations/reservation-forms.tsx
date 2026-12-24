"use client";

import { useState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Reservation } from "@/lib/api/client";
import type { FormState } from "@/lib/form-state";
import { nextTime } from "@/lib/next-time";
import { cancelReservation, reserve, type Target } from "@/lib/station-actions";
import { Confirm } from "../confirm";
import { Choice, Field } from "../form-parts";
import { LocalTime } from "../local-time";
import { buttonClass } from "../styles";
import { Answer, useTelling } from "./telling";

export type CardChoice = { id: string; label: string };

/** Who a charging point is kept for, or a button to keep it for somebody. */
export function Reserving({
  t,
  lang,
  evse,
  reservation,
  hidden,
  target,
  cards,
}: {
  t: Dictionary;
  lang: Locale;
  evse: number;
  reservation?: Reservation;
  /** Technicians don't see who it is for. */
  hidden: boolean;
  /** Those who may change it. */
  target?: Target;
  /** Where something can be reserved now. */
  cards?: CardChoice[];
}) {
  const r = t.reservations;
  return (
    <>
      {reservation && (
        <div className="flex flex-col gap-1 text-sm">
          <p className="font-medium wrap-anywhere">{hidden ? t.statuses.reserved : fill(r.keptFor, { name: reservation.vehicle ?? reservation.card ?? r.someone })}</p>
          <p className="text-muted">
            {r.keptUntil} <LocalTime lang={lang} at={reservation.until} />
          </p>
          {reservation.state === "unsure" && <p className="text-muted">{r.unsure}</p>}
        </div>
      )}
      {target && <Buttons {...{ t, evse, reservation, target, cards }} />}
    </>
  );
}

function Buttons({ t, evse, reservation, target, cards }: { t: Dictionary; evse: number; reservation?: Reservation; target: Target; cards?: CardChoice[] }) {
  const r = t.reservations;
  const { pending, result, tell } = useTelling(t, target);
  const [state, setState] = useState<FormState>({});
  const submit = (form: FormData) => {
    const until = nextTime(String(form.get("time")), new Date());
    if (!until) return setState({ fields: { time: t.reasons.invalid }, values: { time: String(form.get("time")) } });
    setState({ done: true });
    tell(() => reserve(target, { evse, card_id: String(form.get("card")), until: until.toISOString() }), { refused: r.refused });
  };
  return (
    <div className="flex flex-col items-start gap-3 has-[p:only-child:empty]:hidden">
      {reservation ? (
        <button
          type="button"
          disabled={pending || reservation.state === "waiting"}
          onClick={() => tell(() => cancelReservation(target, reservation.id), { agreed: r.cancelled })}
          className={buttonClass("secondary", "sm")}
        >
          {r.cancel}
        </button>
      ) : (
        cards && (
          <Confirm
            button={r.reserve}
            title={fill(r.title, { number: String(evse) })}
            text={cards.length > 0 ? r.text : r.noCards}
            cancel={t.members.cancel}
            state={state}
            variant="secondary"
            disabled={pending}
          >
            {cards.length > 0 && (
              <form action={submit} className="order-first flex w-full flex-col gap-4" noValidate>
                <Choice name="card" label={r.card} hint={cards.length >= 100 ? r.cardHint : undefined}>
                  {cards.map((card) => (
                    <option key={card.id} value={card.id}>
                      {card.label}
                    </option>
                  ))}
                </Choice>
                <Field name="time" type="time" label={r.until} hint={r.untilHint} state={state} />
                <button type="submit" className={`${buttonClass()} self-end`}>
                  {r.reserve}
                </button>
              </form>
            )}
          </Confirm>
        )
      )}
      <Answer result={result} />
    </div>
  );
}
