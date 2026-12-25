import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { getAlarm } from "@/lib/alarms";
import { organisationPath, permissionsOf } from "@/lib/organisations";
import { atSite } from "@/lib/site-pages";
import { Live } from "../../../../live";
import { LocalTime } from "../../../../local-time";
import { localeOf } from "../../../../locale";
import { linkClass } from "../../../../styles";
import { TakeAlarmButton } from "../../../alarm-forms";
import { Back, Rows, State } from "../../../station-parts";
import { Why } from "../../../why";

type Props = PageProps<"/[lang]/organisations/[organisation]/alarms/[alarm]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const lang = await localeOf(params);
  const { organisation, alarm: alarmId } = await params;
  const alarm = await getAlarm(lang, organisation, alarmId);
  return { title: `${getDictionary(lang).alarms.kinds[alarm.kind]}: ${alarm.station ?? alarm.site}` };
}

export default async function AlarmPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const a = t.alarms;
  const { organisation: id, alarm: alarmId } = await params;
  const [alarm, may] = await Promise.all([getAlarm(lang, id, alarmId), permissionsOf(lang, id)]);
  const worker = may("tickets.work");
  const page = (name: string) => organisationPath(lang, id, name);
  const name = alarm.station ?? alarm.site;
  const newTicket = page(`tickets/new?alarm=${alarm.id}&for=${encodeURIComponent(name)}`);
  return (
    <div className="flex flex-col gap-8">
      <Live />
      <div className="flex flex-col gap-3">
        <Back href={page(alarm.closed_at ? "alarms?show=over" : "alarms")}>{a.title}</Back>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{name}</h1>
          <State tone={alarm.closed_at ? "off" : alarm.kind === "unused" ? "busy" : "danger"}>{a.kinds[alarm.kind]}</State>
        </div>
        {alarm.detail && <p className="wrap-anywhere">{alarm.kind === "at_risk" ? alarm.detail : fill(t.stations.error, { error: alarm.detail })}</p>}
      </div>
      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0">
          {may("stations.operate") && alarm.kind !== "at_risk" && (
            <Why t={t} lang={lang} organisation={id} about={{ alarm_id: alarm.id }} station={alarm.station_id} open makeTicket={worker && !alarm.ticket_id ? newTicket : undefined} />
          )}
        </div>
        <div className="flex min-w-0 flex-col items-start gap-4 [&>dl]:w-full">
          <Rows
            rows={[
              [
                t.tickets.where,
                <Link key="place" href={alarm.station_id ? page(`stations/${alarm.station_id}`) : atSite(page("stations"), alarm.site_id)} className={linkClass}>
                  {alarm.station ? `${alarm.station}, ${alarm.site}` : fill(t.tickets.wholeSite, { site: alarm.site })}
                </Link>,
              ],
              [t.stations.since, <LocalTime key="since" lang={lang} at={alarm.since} />],
              [a.closed, alarm.closed_at && <LocalTime key="closed" lang={lang} at={alarm.closed_at} />],
              [
                t.tickets.assignee,
                alarm.taken_at ? fill(a.takenBy, { name: alarm.taken_by ?? t.history.someone }) : a.notTaken,
              ],
              [
                t.tickets.title,
                alarm.ticket_id && (
                  <Link key="ticket" href={page(`tickets/${alarm.ticket_id}`)} className={linkClass}>
                    {fill(t.tickets.one, { number: String(alarm.ticket_number) })}
                  </Link>
                ),
              ],
            ]}
          />
          {worker && !alarm.taken_at && !alarm.closed_at && <TakeAlarmButton t={t} lang={lang} organisation={id} alarm={alarm.id} name={name} />}
          {worker && !alarm.ticket_id && (
            <Link href={newTicket} className={linkClass}>
              {t.tickets.add}
            </Link>
          )}
        </div>
      </div>
    </div>
  );
}
