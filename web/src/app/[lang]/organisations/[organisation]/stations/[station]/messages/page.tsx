import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Message } from "@/lib/api/client";
import { pretty } from "@/lib/messages";
import { may, organisationPath } from "@/lib/organisations";
import { getStation, listMessages, MESSAGES_PAGE } from "@/lib/stations";
import { Live } from "../../../../../live";
import { LocalTime } from "../../../../../local-time";
import { localeOf, queryValue } from "../../../../../locale";
import { buttonClass, cardClass, inputClass } from "../../../../../styles";
import { Back, State } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/[station]/messages">;

// What stations and the gateway mostly say, as suggestions. Any other word can be typed.
const ACTIONS = [
  ...["Authorize", "BootNotification", "MeterValues", "StartTransaction", "StatusNotification", "StopTransaction", "TransactionEvent"],
  ...["RemoteStartTransaction", "RemoteStopTransaction", "RequestStartTransaction", "RequestStopTransaction", "Reset", "SendLocalList", "UnlockConnector"],
];

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const lang = await localeOf(params);
  const { organisation, station } = await params;
  return { title: `${getDictionary(lang).messages.title}: ${(await getStation(lang, organisation, station)).name}` };
}

export default async function MessagesPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const m = t.messages;
  const { organisation: id, station: stationId } = await params;
  if (!(await may(lang, id, "stations.operate"))) notFound();
  const [action, from, session, before] = await Promise.all(
    ["action", "from", "session", "before"].map((name) => queryValue(searchParams, name)),
  );
  const [station, messages] = await Promise.all([
    getStation(lang, id, stationId),
    listMessages(lang, id, stationId, {
      action: action.trim() || undefined,
      from_station: from ? from === "station" : undefined,
      session_id: session || undefined,
      before: before || undefined,
    }),
  ]);
  const path = organisationPath(lang, id, `stations/${stationId}/messages`);
  const kept = { ...(action && { action }), ...(from && { from }), ...(session && { session }) };
  const filtered = Object.keys(kept).length > 0;
  return (
    <section className="flex flex-col gap-5">
      {!before && <Live station={stationId} />}
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, session ? `sessions/${session}` : `stations/${stationId}`)}>{session ? t.sessions.one : station.name}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{session ? m.ofSession : m.title}</h1>
        <p className="max-w-prose text-muted">{m.intro}</p>
      </div>
      <form action={path} role="search" className="flex flex-wrap items-end gap-3">
        {session && <input type="hidden" name="session" value={session} />}
        <label className="flex min-w-0 flex-1 basis-56 flex-col gap-1.5 text-sm font-medium">
          {m.action}
          <input name="action" list="actions" defaultValue={action} key={action} maxLength={100} autoComplete="off" className={inputClass} />
          <datalist id="actions">
            {ACTIONS.map((name) => (
              <option key={name} value={name} />
            ))}
          </datalist>
        </label>
        <label className="flex min-w-0 flex-1 basis-48 flex-col gap-1.5 text-sm font-medium">
          {m.sender}
          <select name="from" defaultValue={from} key={`from-${from}`} className={inputClass}>
            <option value="">{m.both}</option>
            <option value="station">{m.fromStation}</option>
            <option value="gateway">{m.fromGateway}</option>
          </select>
        </label>
        <button type="submit" className={buttonClass("secondary")}>
          {m.filter}
        </button>
      </form>
      {messages.length > 0 ? (
        <ul className={`${cardClass} divide-y divide-line`}>
          {messages.map((message) => (
            <li key={message.id}>
              <Exchange t={t} lang={lang} message={message} />
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-muted">{before ? m.end : filtered ? m.notFound : m.none}</p>
      )}
      <div className="flex flex-wrap gap-3">
        {(before || filtered) && (
          <Link href={path} className={buttonClass("secondary", "sm")}>
            {m.all}
          </Link>
        )}
        {messages.length === MESSAGES_PAGE && (
          <Link href={`${path}?${new URLSearchParams({ ...kept, before: messages[messages.length - 1].id })}`} className={buttonClass("secondary", "sm")}>
            {m.older}
          </Link>
        )}
      </div>
    </section>
  );
}

/** A message and what the other side said to it. */
function Exchange({ t, lang, message }: { t: Dictionary; lang: Locale; message: Message }) {
  const m = t.messages;
  const { answer } = message;
  return (
    <details className="group">
      <summary className="flex cursor-pointer flex-wrap items-center gap-x-4 gap-y-1.5 px-5 py-3 transition-colors hover:bg-hover in-[li:first-child]:rounded-t-xl in-[li:last-child]:rounded-b-xl">
        <svg aria-hidden viewBox="0 0 20 20" className="size-4 shrink-0 text-muted transition-transform group-open:rotate-90" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="m8 5 5 5-5 5" />
        </svg>
        <span className="min-w-0 flex-1 basis-48 font-medium wrap-anywhere">{message.action ?? m.unreadable}</span>
        <span className="text-sm text-muted">{message.from_station ? m.fromStation : m.fromGateway}</span>
        {!answer ? <State tone="off">{m.unanswered}</State> : answer.error ? <State tone="danger">{m.error}</State> : <State tone="free">{m.answered}</State>}
        <span className="text-sm text-muted tabular-nums">
          <LocalTime lang={lang} at={message.at} seconds />
        </span>
      </summary>
      <div className="grid gap-4 px-5 pt-1 pb-5 lg:grid-cols-2">
        <Content title={m.request} text={message.content} />
        {answer && (
          <Content
            title={fill(m.answer, { milliseconds: String(Math.max(0, Date.parse(answer.at) - Date.parse(message.at))) })}
            text={answer.content}
          />
        )}
      </div>
    </details>
  );
}

function Content({ title, text }: { title: string; text: string }) {
  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <h2 className="text-sm text-muted">{title}</h2>
      <pre tabIndex={0} role="region" aria-label={title} className="max-h-96 overflow-auto rounded-lg border border-line bg-background p-3 font-mono text-xs">
        {pretty(text)}
      </pre>
    </div>
  );
}
