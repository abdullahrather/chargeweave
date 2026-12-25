import Link from "next/link";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Investigation } from "@/lib/api/client";
import { canAsk, listInvestigations } from "@/lib/assistant";
import { pretty } from "@/lib/messages";
import { namesOf, placesIn } from "@/lib/names";
import { organisationPath } from "@/lib/organisations";
import { Fresh } from "../fresh";
import { LocalTime } from "../local-time";
import { buttonClass, cardClass } from "../styles";
import { Sources } from "./answer-parts";
import { FindOut } from "./find-out";

type Common = { t: Dictionary; lang: Locale; organisation: string; station: string | null | undefined };
type Evidence = Investigation["messages"][number];

/** What the assistant found out about an alarm or a ticket, and a way to ask it. */
export async function Why({ about, open, makeTicket, ...common }: Common & { about: { alarm_id: string } | { ticket_id: string }; open: boolean; makeTicket?: string }) {
  const { t, lang, organisation, station } = common;
  const [reports, possible] = await Promise.all([listInvestigations(lang, organisation, about), canAsk(lang, organisation)]);
  const asks = possible && open;
  if (reports.length === 0 && !asks) return null;
  const names = await namesOf(lang, organisation, reports.flatMap((one) => [...placesIn(one.lookups), ...one.messages.map(({ station_id }) => station_id)]));
  const [newest, ...earlier] = reports;
  return (
    <section className="flex min-w-0 flex-col gap-4">
      <h2 className="text-lg font-semibold tracking-tight">{t.why.title}</h2>
      {newest ? <Report {...common} names={names} one={newest} makeTicket={makeTicket} /> : <p className="max-w-prose text-muted">{t.why.intro}</p>}
      {asks && (
        <Fresh>
          <FindOut t={t} lang={lang} base={organisationPath(lang, organisation)} about={about} again={reports.length > 0} />
        </Fresh>
      )}
      {earlier.length > 0 && (
        <details>
          <summary className="w-fit cursor-pointer text-sm font-medium text-link underline-offset-4 hover:underline">{fill(t.why.earlier, { count: String(earlier.length) })}</summary>
          <div className="mt-4 flex flex-col gap-4">
            {earlier.map((one) => (
              <Report key={one.id} {...common} station={station} names={names} one={one} />
            ))}
          </div>
        </details>
      )}
    </section>
  );
}

function Report({ t, lang, organisation, station, names, one, makeTicket }: Common & { names: Record<string, string>; one: Investigation; makeTicket?: string }) {
  const y = t.why;
  const { summary, findings, unknown, ticket } = one.report;
  const messages = new Map(one.messages.map((message) => [message.id, message]));
  const heading = "text-sm text-muted";
  return (
    <article className={`${cardClass} flex min-w-0 animate-enter flex-col gap-6 p-5 wrap-anywhere`}>
      <p className="max-w-prose text-lg">{summary}</p>
      <div className="flex flex-col gap-3">
        <h3 className={heading}>{y.findings}</h3>
        <ol className="flex list-decimal flex-col gap-3 pl-5 marker:text-muted">
          {findings.map((finding, i) => {
            const shown = finding.message_ids.flatMap((id) => messages.get(id) ?? []);
            return (
              <li key={i} className="pl-1">
                <p className="max-w-prose">{finding.text}</p>
                {shown.length > 0 && (
                  <details className="mt-1.5">
                    <summary className="w-fit cursor-pointer text-sm font-medium text-link underline-offset-4 hover:underline">{fill(y.messages, { count: String(shown.length) })}</summary>
                    <ul className="mt-3 flex flex-col gap-4">
                      {shown.map((message) => (
                        <Said key={message.id} t={t} lang={lang} message={message} other={message.station_id !== station ? names[message.station_id ?? ""] : undefined} />
                      ))}
                    </ul>
                  </details>
                )}
              </li>
            );
          })}
        </ol>
      </div>
      {unknown.length > 0 && (
        <div className="flex flex-col gap-3">
          <h3 className={heading}>{y.unknown}</h3>
          <ul className="flex max-w-prose list-disc flex-col gap-1.5 pl-5 marker:text-muted">
            {unknown.map((line, i) => (
              <li key={i} className="pl-1">
                {line}
              </li>
            ))}
          </ul>
        </div>
      )}
      <div className="flex flex-col items-start gap-3 rounded-lg bg-hover p-4">
        <h3 className={heading}>{y.ticket}</h3>
        <p className="font-medium">{ticket.title}</p>
        {ticket.description && <p className="max-w-prose whitespace-pre-line">{ticket.description}</p>}
        <p className={heading}>
          {t.tickets.kinds[ticket.kind]} · {t.tickets.priority}: {t.tickets.priorities[ticket.priority]}
        </p>
        {makeTicket && (
          <Link href={`${makeTicket}&report=${one.id}`} className={buttonClass("primary", "sm")}>
            {y.make}
          </Link>
        )}
      </div>
      <Sources t={t} base={organisationPath(lang, organisation)} lookups={one.lookups} names={names} />
      <p className="text-sm text-muted">
        {fill(y.canBeWrong, { model: one.model })} {fill(y.made, { name: one.made_by ?? t.history.someone })}, <LocalTime lang={lang} at={one.made_at} />
      </p>
    </article>
  );
}

function Said({ t, lang, message, other }: { t: Dictionary; lang: Locale; message: Evidence; other?: string }) {
  const m = t.messages;
  const action = message.action ?? m.unreadable;
  return (
    <li className="flex min-w-0 flex-col gap-1.5">
      <p className="text-sm">
        <span className="font-medium">{action}</span>{" "}
        <span className="text-muted">
          · {message.from_station ? m.fromStation : m.fromGateway} · <LocalTime lang={lang} at={message.at} seconds />
          {other && ` · ${fill(t.why.ofStation, { name: other })}`}
        </span>
      </p>
      {[message.content, message.answer].map(
        (text, i) =>
          text && (
            <pre key={i} tabIndex={0} role="region" aria-label={i === 0 ? action : m.answered} className="max-h-64 overflow-auto rounded-lg border border-line bg-background p-3 font-mono text-xs">
              {pretty(text)}
            </pre>
          ),
      )}
    </li>
  );
}
