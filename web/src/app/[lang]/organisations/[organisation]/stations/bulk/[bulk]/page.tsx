import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { getBulkCommand } from "@/lib/bulk";
import { describeOrder, progressOf, STATUS_TONES } from "@/lib/bulk-progress";
import { organisationPath } from "@/lib/organisations";
import { mayOperate } from "@/lib/stations";
import { Live } from "../../../../../live";
import { LocalTime } from "../../../../../local-time";
import { localeOf } from "../../../../../locale";
import { cardClass, linkClass } from "../../../../../styles";
import { StopBulkButton } from "../../../../bulk-forms";
import { Back, State } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/bulk/[bulk]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).bulk.title };
}

export default async function BulkProgressPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id, bulk: bulkId } = await params;
  if (!(await mayOperate(lang, id))) notFound();
  const { bulk, stations } = await getBulkCommand(lang, id, bulkId);
  const { all, done, queued, words, statuses } = progressOf(bulk.counts);
  return (
    <div className="flex flex-col gap-6">
      <Live />
      <Back href={organisationPath(lang, id, "stations/bulk")}>{t.bulk.title}</Back>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="text-xl font-semibold tracking-tight">{describeOrder(t, bulk.command)}</h1>
          <p className="text-muted">
            {bulk.asked_by ?? t.history.someone} · <LocalTime lang={lang} at={bulk.created_at} />
          </p>
        </div>
        {queued > 0 && <StopBulkButton t={t} lang={lang} organisation={id} bulk={bulk.id} />}
      </div>
      <section className={`${cardClass} flex flex-col gap-4 p-5`}>
        <p className="font-medium tabular-nums">
          {fill(t.bulk.done, words)}
          {bulk.stopped_at && <span className="text-muted"> · {t.bulk.stopped}</span>}
        </p>
        <div role="progressbar" aria-label={t.bulk.progress} aria-valuemin={0} aria-valuemax={all} aria-valuenow={done} className="h-2 overflow-hidden rounded-full bg-line">
          <div className="h-full rounded-full bg-primary transition-[width] duration-500 ease-out" style={{ width: `${all ? (done / all) * 100 : 100}%` }} />
        </div>
        <ul className="flex flex-wrap gap-2">
          {statuses.map(([status, count]) => (
            <li key={status}>
              <State tone={STATUS_TONES[status]}>
                <span className="tabular-nums">{count}</span> {t.bulk.statuses[status]}
              </State>
            </li>
          ))}
        </ul>
      </section>
      <ul className={`${cardClass} divide-y divide-line`}>
        {stations.map((station) => (
          <li key={station.station_id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 px-5 py-3">
            <span className="min-w-0">
              <Link href={organisationPath(lang, id, `stations/${station.station_id}`)} className={`${linkClass} wrap-anywhere`}>
                {station.name}
              </Link>
              <span className="block text-sm text-muted wrap-anywhere">{station.site}</span>
            </span>
            <State tone={STATUS_TONES[station.status]}>{t.bulk.statuses[station.status]}</State>
          </li>
        ))}
      </ul>
    </div>
  );
}
