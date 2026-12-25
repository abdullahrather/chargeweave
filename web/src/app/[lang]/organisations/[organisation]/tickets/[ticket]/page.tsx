import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { listChecklists } from "@/lib/checklists";
import { organisationPath, permissionsOf } from "@/lib/organisations";
import { listPartPlaces, listParts } from "@/lib/parts";
import { atSite } from "@/lib/site-pages";
import { describeChanges } from "@/lib/ticket-story";
import { getTicket, listWorkers } from "@/lib/tickets";
import { Fresh } from "../../../../fresh";
import { Live } from "../../../../live";
import { LocalTime } from "../../../../local-time";
import { localeOf } from "../../../../locale";
import { cardClass, linkClass } from "../../../../styles";
import { Back, Rows } from "../../../station-parts";
import { Why } from "../../../why";
import { PartsOfTicket } from "../../../part-forms";
import { ChecklistOfTicket, GiveChecklistForm } from "../../../ticket-checklists";
import { EditTicketForm, UpdateTicketForm } from "../../../ticket-forms";
import { Due, TicketState } from "../../../ticket-parts";
import { Photos } from "../../../ticket-photos";

type Props = PageProps<"/[lang]/organisations/[organisation]/tickets/[ticket]">;

const heading = "text-lg font-semibold tracking-tight";

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { organisation, ticket } = await params;
  const { number, title } = await getTicket(await localeOf(params), organisation, ticket);
  return { title: `#${number} ${title}` };
}

export default async function TicketPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const w = t.tickets;
  const { organisation: id, ticket: ticketId } = await params;
  const [ticket, may] = await Promise.all([getTicket(lang, id, ticketId), permissionsOf(lang, id)]);
  const worker = may("tickets.work");
  const open = worker && ticket.state !== "done";
  const [workers, checklists, parts, places] = await Promise.all([
    worker ? listWorkers(lang, id) : [],
    open ? listChecklists(lang, id) : [],
    open ? listParts(lang, id) : [],
    open ? listPartPlaces(lang, id) : [],
  ]);
  const used = new Set(ticket.checklists.map(({ name }) => name));
  const others = checklists.filter(({ name }) => !used.has(name));
  const loose = ticket.photos.filter(({ step_id }) => step_id === null);
  const common = { t, lang, organisation: id, ticket: ticket.id };
  const page = (name: string) => organisationPath(lang, id, name);
  const alarm = ticket.alarm;
  return (
    <div className="flex flex-col gap-8">
      <Live />
      <div className="flex flex-col gap-3">
        <Back href={page("tickets")}>{w.title}</Back>
        <p className="text-sm text-muted">{fill(w.one, { number: String(ticket.number) })}</p>
        <div className="-mt-2 flex flex-wrap items-center gap-x-4 gap-y-2">
          <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{ticket.title}</h1>
          <TicketState t={t} ticket={ticket} />
        </div>
        {ticket.description && <p className="max-w-prose whitespace-pre-line wrap-anywhere">{ticket.description}</p>}
      </div>
      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="flex min-w-0 flex-col gap-10">
          {(ticket.checklists.length > 0 || others.length > 0) && (
            <section className="flex flex-col gap-4">
              <h2 className={heading}>{t.checklists.title}</h2>
              {ticket.checklists.map((checklist) => (
                <ChecklistOfTicket key={checklist.id} {...common} checklist={checklist} photos={ticket.photos} open={open} />
              ))}
              {others.length > 0 && <GiveChecklistForm {...common} checklists={others} />}
            </section>
          )}
          {(open || loose.length > 0) && (
            <section className="flex flex-col gap-4">
              <h2 className={heading}>{t.photos.title}</h2>
              <Photos {...common} photos={loose} open={open} label={ticket.title} />
            </section>
          )}
          {(ticket.parts.length > 0 || (parts.length > 0 && places.length > 0)) && (
            <section className="flex flex-col gap-4">
              <h2 className={heading}>{t.parts.title}</h2>
              <PartsOfTicket {...common} used={ticket.parts} parts={parts} places={places} open={open} />
            </section>
          )}
          {may("stations.operate") && ticket.alarm?.kind !== "at_risk" && (
            <Why t={t} lang={lang} organisation={id} about={{ ticket_id: ticket.id }} station={ticket.station_id} open={ticket.state !== "done"} />
          )}
          <section className="flex min-w-0 flex-col gap-4">
            <h2 className={heading}>{w.story}</h2>
            <ol className="flex flex-col">
              {ticket.entries.map((entry, at) => {
                const by = entry.by ?? t.history.someone;
                const changes = describeChanges(t, lang, entry.changes);
                return (
                  <li key={entry.id} className="relative flex gap-4 pb-6 last:pb-0">
                    {at < ticket.entries.length - 1 && <span aria-hidden className="absolute top-4 bottom-0 left-[5px] w-0.5 bg-line" />}
                    <span aria-hidden className={`relative mt-1.5 size-3 shrink-0 rounded-full border-2 border-background ${entry.note ? "bg-primary" : "bg-muted"}`} />
                    <div className="flex min-w-0 flex-1 flex-col gap-1.5">
                      <p className="text-sm text-muted">
                        {at === 0 ? fill(w.made, { name: by }) : <span className="font-medium text-foreground wrap-anywhere">{by}</span>} · <LocalTime lang={lang} at={entry.at} />
                      </p>
                      {entry.note && <p className={`${cardClass} px-4 py-3 whitespace-pre-line wrap-anywhere`}>{entry.note}</p>}
                      {changes.map((change) => (
                        <p key={change} className="text-sm wrap-anywhere">
                          {change}
                        </p>
                      ))}
                    </div>
                  </li>
                );
              })}
            </ol>
          </section>
        </div>
        <div className="flex min-w-0 flex-col gap-8">
          <Rows
            rows={[
              [
                w.where,
                <Link key="place" href={ticket.station_id ? page(`stations/${ticket.station_id}`) : atSite(page("stations"), ticket.site_id)} className={linkClass}>
                  {ticket.station ? `${ticket.station}, ${ticket.site}` : fill(w.wholeSite, { site: ticket.site })}
                </Link>,
              ],
              [w.kind, w.kinds[ticket.kind]],
              [w.priority, w.priorities[ticket.priority]],
              [w.assignee, ticket.assignee ?? w.nobody],
              [w.due, ticket.due_on && <Due key="due" t={t} lang={lang} ticket={ticket} short />],
              [
                w.alarm,
                alarm && (
                  <span key="alarm">
                    {t.alarms.kinds[alarm.kind]}
                    {alarm.detail && ` (${alarm.detail})`}
                    <span className="block text-muted">
                      {alarm.closed_at ? t.alarms.closed : t.stations.since} <LocalTime lang={lang} at={alarm.closed_at ?? alarm.since} />
                    </span>
                  </span>
                ),
              ],
            ]}
          />
          {worker && (
            <Fresh>
              <section className="flex flex-col gap-4">
                <h2 className={heading}>{w.update}</h2>
                <UpdateTicketForm t={t} lang={lang} organisation={id} workers={workers} ticket={ticket} />
              </section>
              <details>
                <summary className="w-fit cursor-pointer text-sm font-medium text-link underline-offset-4 hover:underline">{w.edit}</summary>
                <div className="mt-4">
                  <EditTicketForm t={t} lang={lang} organisation={id} ticket={ticket} />
                </div>
              </details>
            </Fresh>
          )}
        </div>
      </div>
    </div>
  );
}
