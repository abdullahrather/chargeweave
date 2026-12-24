import Link from "next/link";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Ticket } from "@/lib/api/client";
import { organisationPath } from "@/lib/organisations";
import { todayInGermany } from "@/lib/price-days";
import type { Tone } from "@/lib/station-state";
import { isLate } from "@/lib/ticket-story";
import { day } from "@/lib/units";
import { cardClass } from "../styles";
import { State } from "./state";

const tones: Record<Ticket["state"], Tone> = { open: "busy", in_progress: "active", waiting: "off", done: "free" };

export function TicketState({ t, ticket }: { t: Dictionary; ticket: Pick<Ticket, "state"> }) {
  return <State tone={tones[ticket.state]}>{t.tickets.states[ticket.state]}</State>;
}

/** When it is due, in red once that is over. With `short` only the day, where a label stands beside it. */
export function Due({ t, lang, ticket, short }: { t: Dictionary; lang: Locale; ticket: Ticket; short?: boolean }) {
  if (!ticket.due_on) return null;
  const late = isLate(ticket, todayInGermany(new Date()));
  const when = day(lang, ticket.due_on);
  return <span className={late ? "text-danger" : undefined}>{late ? fill(t.tickets.late, { day: when }) : short ? when : fill(t.tickets.dueOn, { day: when })}</span>;
}

export function Tickets({ t, lang, organisation, tickets }: { t: Dictionary; lang: Locale; organisation: string; tickets: Ticket[] }) {
  const w = t.tickets;
  return (
    <ul className={`${cardClass} divide-y divide-line`}>
      {tickets.map((ticket) => (
        <li key={ticket.id} className="relative flex flex-wrap items-center gap-x-6 gap-y-2 px-5 py-4 transition-colors first:rounded-t-xl last:rounded-b-xl hover:bg-hover">
          <div className="min-w-0 flex-1 basis-64">
            <Link
              href={organisationPath(lang, organisation, `tickets/${ticket.id}`)}
              className="font-medium underline-offset-4 wrap-anywhere after:absolute after:inset-0 hover:underline"
            >
              {ticket.title}
            </Link>
            <p className="text-sm text-muted wrap-anywhere">
              #{ticket.number} · {w.kinds[ticket.kind]} · {ticket.station ? `${ticket.station}, ${ticket.site}` : ticket.site}
            </p>
          </div>
          <div className="flex w-full flex-col gap-1 text-sm sm:w-44">
            <span className="text-muted wrap-anywhere">{ticket.assignee ?? w.nobody}</span>
            <Due t={t} lang={lang} ticket={ticket} />
          </div>
          <div className="flex w-full items-center gap-3 text-sm sm:w-52 sm:justify-end">
            {(ticket.priority === "urgent" || ticket.priority === "high") && ticket.state !== "done" && (
              <span className={`rounded-full px-2.5 py-0.5 font-medium ${ticket.priority === "urgent" ? "bg-danger-soft text-danger" : "bg-hover"}`}>
                {w.priorities[ticket.priority]}
              </span>
            )}
            <TicketState t={t} ticket={ticket} />
          </div>
        </li>
      ))}
    </ul>
  );
}
