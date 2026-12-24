"use client";

import type { Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { partnerCommandResult, tellPartner } from "@/lib/elsewhere-actions";
import { Choice } from "../form-parts";
import { buttonClass } from "../styles";
import type { CardChoice } from "./reservation-forms";
import { Answer, useTelling } from "./telling";

type Common = { t: Dictionary; lang: Locale; organisation: string };
type Whose = { partner_id: string; country_code: string; party_id: string };

function useTellingPartner({ t, lang, organisation }: Common, agreed: string) {
  const { pending, result, tell } = useTelling(t, (id) => partnerCommandResult(lang, organisation, id));
  const { refused, unanswered } = t.elsewhere;
  const texts = { agreed, refused: refused as Record<string, string>, unanswered };
  return { pending, result, tell: (command: Parameters<typeof tellPartner>[2]) => tell(() => tellPartner(lang, organisation, command), texts) };
}

/** Has a partner's station start for one of our cards. */
export function StartAtPartner({
  whose,
  location,
  points,
  cards,
  hint,
  ...common
}: Common & { whose: Whose; location: string; points: { evse: string; connector: string; label: string }[]; cards: CardChoice[]; hint?: string }) {
  const e = common.t.elsewhere;
  const { pending, result, tell } = useTellingPartner(common, e.started);
  const start = (form: FormData) => {
    const point = points[Number(form.get("point"))];
    if (!point) return;
    tell({ kind: "start", ...whose, location_id: location, evse_uid: point.evse, connector_id: point.connector, card_id: String(form.get("card")) });
  };
  return (
    <form
      onSubmit={(event) => {
        // As an action, React would forget what was chosen.
        event.preventDefault();
        start(new FormData(event.currentTarget));
      }}
      className="flex flex-col gap-4"
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <Choice name="point" label={e.point}>
          {points.map(({ evse, connector, label }, number) => (
            <option key={`${evse} ${connector}`} value={number}>
              {label}
            </option>
          ))}
        </Choice>
        <Choice name="card" label={e.card} hint={hint}>
          {cards.map((card) => (
            <option key={card.id} value={card.id}>
              {card.label}
            </option>
          ))}
        </Choice>
      </div>
      <button type="submit" disabled={pending} className={`${buttonClass()} self-start`}>
        {common.t.commands.start}
      </button>
      <Answer result={result} />
    </form>
  );
}

export function StopAtPartner({ whose, session, ...common }: Common & { whose: Whose; session: string }) {
  const e = common.t.elsewhere;
  const { pending, result, tell } = useTellingPartner(common, e.stopped);
  return (
    <div className="flex flex-col items-end gap-2">
      <button type="button" disabled={pending} onClick={() => tell({ kind: "stop", ...whose, session_id: session })} className={buttonClass("secondary", "sm")}>
        {e.stop}
      </button>
      <Answer result={result} />
    </div>
  );
}
