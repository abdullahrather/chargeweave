import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Alarm } from "@/lib/api/client";
import { ALARMS_PAGE, getAlarmSettings, listAlarms } from "@/lib/alarms";
import { canAsk } from "@/lib/assistant";
import { getOrganisation, organisationPath, permissionsOf } from "@/lib/organisations";
import { atSite } from "@/lib/site-pages";
import { Live } from "../../../live";
import { LocalTime } from "../../../local-time";
import { localeOf, queryValue } from "../../../locale";
import { buttonClass, cardClass, linkClass } from "../../../styles";
import { EmailMeForm, TakeAlarmButton } from "../../alarm-forms";
import { State } from "../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/alarms">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).alarms.title };
}

export default async function AlarmsPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  const [show, before] = await Promise.all(["show", "before"].map((name) => queryValue(searchParams, name)));
  const over = show === "over";
  const [organisation, alarms, settings] = await Promise.all([
    getOrganisation(lang, id),
    listAlarms(lang, id, { open: !over, before: before || undefined }),
    getAlarmSettings(lang, id),
  ]);
  const [may, assistant] = await Promise.all([permissionsOf(lang, id), canAsk(lang, id)]);
  const worker = may("tickets.work");
  const path = organisationPath(lang, id, "alarms");
  const older = new URLSearchParams({ ...(over && { show }), before: alarms.at(-1)?.id ?? "" });
  const a = t.alarms;
  return (
    <div className="flex flex-col gap-6">
      <Live />
      <div className="flex flex-wrap items-center gap-4">
        <h1 className="text-xl font-semibold tracking-tight">{a.title}</h1>
        <nav aria-label={a.views} className="flex rounded-lg border border-line bg-surface p-0.5 text-sm font-medium">
          {[
            { href: path, label: a.open, current: !over },
            { href: `${path}?show=over`, label: a.over, current: over },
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
      </div>
      {alarms.length > 0 ? (
        <ul className={`${cardClass} divide-y divide-line`}>
          {alarms.map((alarm) => (
            <AlarmRow key={alarm.id} {...{ t, lang, alarm, worker }} canFind={assistant && may("stations.operate")} organisation={organisation.id} />
          ))}
        </ul>
      ) : (
        <section className={`${cardClass} flex flex-col gap-1 p-8`}>
          <h2 className="text-lg font-semibold tracking-tight">{over || before ? a.noneOver : a.none}</h2>
          {!over && !before && <p className="text-muted">{a.noneText}</p>}
        </section>
      )}
      <div className="flex flex-wrap gap-3 empty:hidden">
        {before && (
          <Link href={over ? `${path}?show=over` : path} className={buttonClass("secondary", "sm")}>
            {t.history.newest}
          </Link>
        )}
        {alarms.length === ALARMS_PAGE && (
          <Link href={`${path}?${older}`} className={buttonClass("secondary", "sm")}>
            {a.older}
          </Link>
        )}
      </div>
      {worker && (
        <section className="flex max-w-prose flex-col gap-2 border-t border-line pt-6">
          <h2 className="font-semibold tracking-tight">{a.emails}</h2>
          {settings.email_minutes === null ? (
            <p className="text-muted">{a.emailsNever}</p>
          ) : (
            <EmailMeForm t={t} lang={lang} organisation={organisation.id} wanted={settings.email_me} />
          )}
          {may("organisation.manage") && (
            <Link href={organisationPath(lang, id, "settings")} className={`${linkClass} self-start`}>
              {a.change}
            </Link>
          )}
        </section>
      )}
    </div>
  );
}

function AlarmRow({ t, lang, organisation, alarm, worker, canFind }: { t: Dictionary; lang: Locale; organisation: string; alarm: Alarm; worker: boolean; canFind: boolean }) {
  const a = t.alarms;
  const page = (name: string) => organisationPath(lang, organisation, name);
  const name = alarm.station ?? alarm.site;
  return (
    <li className="flex flex-wrap items-center gap-x-6 gap-y-3 px-5 py-4">
      <div className="min-w-0 flex-1 basis-64">
        <Link
          href={alarm.station_id ? page(`stations/${alarm.station_id}`) : atSite(page("stations"), alarm.site_id)}
          className={`${linkClass} wrap-anywhere`}
        >
          {name}
        </Link>
        <p className="text-sm text-muted wrap-anywhere">{alarm.station ? alarm.site : a.wholeSite}</p>
        {alarm.detail && <p className="text-sm wrap-anywhere">{alarm.kind === "at_risk" ? alarm.detail : fill(t.stations.error, { error: alarm.detail })}</p>}
      </div>
      <div className="flex flex-col items-start gap-1.5 sm:w-52">
        <State tone={alarm.closed_at ? "off" : alarm.kind === "unused" ? "busy" : "danger"}>{a.kinds[alarm.kind]}</State>
        <p className="text-sm text-muted">
          {t.stations.since} <LocalTime lang={lang} at={alarm.since} />
        </p>
        {alarm.closed_at && (
          <p className="text-sm text-muted">
            {a.closed} <LocalTime lang={lang} at={alarm.closed_at} />
          </p>
        )}
      </div>
      <div className="flex flex-col items-start gap-1.5 text-sm sm:w-40 sm:items-end sm:text-right">
        {alarm.taken_at ? (
          <span className="text-muted wrap-anywhere">{fill(a.takenBy, { name: alarm.taken_by ?? t.history.someone })}</span>
        ) : alarm.closed_at ? (
          <span className="text-muted">{a.notTaken}</span>
        ) : worker ? (
          <TakeAlarmButton t={t} lang={lang} organisation={organisation} alarm={alarm.id} name={name} />
        ) : (
          <span className="text-muted">{a.notTaken}</span>
        )}
        {alarm.ticket_id ? (
          <Link href={page(`tickets/${alarm.ticket_id}`)} className={linkClass}>
            {fill(t.tickets.one, { number: String(alarm.ticket_number) })}
          </Link>
        ) : (
          worker && (
            <Link href={page(`tickets/new?alarm=${alarm.id}&for=${encodeURIComponent(name)}`)} aria-label={fill(t.tickets.addFor, { name })} className={linkClass}>
              {t.tickets.add}
            </Link>
          )
        )}
        {canFind && alarm.kind !== "at_risk" && (
          <Link href={page(`alarms/${alarm.id}`)} aria-label={fill(t.why.findFor, { name })} className={linkClass}>
            {t.why.find}
          </Link>
        )}
      </div>
    </li>
  );
}
