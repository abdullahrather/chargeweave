import type { Metadata } from "next";
import Link from "next/link";
import { getDictionary } from "@/i18n/dictionaries";
import { organisationPath } from "@/lib/organisations";
import { mayWork } from "@/lib/stations";
import { listTickets, TICKETS_PAGE } from "@/lib/tickets";
import { Live } from "../../../live";
import { localeOf, queryValue } from "../../../locale";
import { buttonClass, cardClass, linkClass } from "../../../styles";
import { Tickets } from "../../ticket-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/tickets">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).tickets.title };
}

export default async function TicketsPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const w = t.tickets;
  const { organisation: id } = await params;
  const show = await queryValue(searchParams, "show");
  const skip = Math.min(100_000, Number(/^\d+$/.exec((await queryValue(searchParams, "skip")) ?? "")?.[0] ?? 0));
  const [done, mine] = [show === "done", show === "mine"];
  const [tickets, worker] = await Promise.all([listTickets(lang, id, { done, mine, skip }), mayWork(lang, id)]);
  const path = organisationPath(lang, id, "tickets");
  const view = done || mine ? `${path}?show=${show}` : path;
  const more = new URLSearchParams({ ...((done || mine) && { show: show! }), skip: String(skip + TICKETS_PAGE) });
  return (
    <div className="flex flex-col gap-6">
      <Live />
      <div className="flex flex-wrap items-center gap-4">
        <h1 className="text-xl font-semibold tracking-tight">{w.title}</h1>
        <nav aria-label={w.views} className="flex rounded-lg border border-line bg-surface p-0.5 text-sm font-medium">
          {[
            { href: path, label: w.open, current: !done && !mine },
            { href: `${path}?show=mine`, label: w.mine, current: mine },
            { href: `${path}?show=done`, label: w.done, current: done },
          ].map(({ href, label, current }) => (
            <Link
              key={href}
              href={href}
              aria-current={current ? "page" : undefined}
              className="rounded-md px-3 py-1.5 text-muted transition-colors hover:text-foreground aria-[current]:bg-hover aria-[current]:text-foreground"
            >
              {label}
            </Link>
          ))}
        </nav>
        {worker && (
          <Link href={`${path}/new`} className={`${buttonClass("primary", "sm")} sm:ml-auto`}>
            {w.add}
          </Link>
        )}
      </div>
      <p className="-mt-3 text-muted">
        {w.intro}{" "}
        <Link href={`${path}/checklists`} className={linkClass}>
          {t.checklists.title}
        </Link>
        {" · "}
        <Link href={`${path}/parts`} className={linkClass}>
          {t.parts.title}
        </Link>
      </p>
      {tickets.length > 0 ? (
        <Tickets t={t} lang={lang} organisation={id} tickets={tickets} />
      ) : (
        <section className={`${cardClass} flex flex-col gap-1 p-8`}>
          <h2 className="text-lg font-semibold tracking-tight">{done || skip ? w.noneDone : mine ? w.noneMine : w.none}</h2>
          {!done && !mine && !skip && worker && <p className="text-muted">{w.noneText}</p>}
        </section>
      )}
      <div className="flex flex-wrap gap-3 empty:hidden">
        {skip > 0 && (
          <Link href={view} className={buttonClass("secondary", "sm")}>
            {w.first}
          </Link>
        )}
        {tickets.length === TICKETS_PAGE && (
          <Link href={`${path}?${more}`} className={buttonClass("secondary", "sm")}>
            {w.next}
          </Link>
        )}
      </div>
    </div>
  );
}
