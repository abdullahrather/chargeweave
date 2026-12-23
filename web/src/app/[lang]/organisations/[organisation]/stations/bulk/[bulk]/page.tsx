import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { BULK_PAGE, getBulkCommand } from "@/lib/bulk";
import { behind, describeOrder, progressOf, STATUS_TONES } from "@/lib/bulk-progress";
import { organisationPath } from "@/lib/organisations";
import { mayOperate } from "@/lib/stations";
import { Live } from "../../../../../live";
import { LocalTime } from "../../../../../local-time";
import { localeOf, queryValue } from "../../../../../locale";
import { buttonClass, cardClass, linkClass } from "../../../../../styles";
import { StopBulkButton } from "../../../../bulk-forms";
import { Back, State } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/bulk/[bulk]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).bulk.title };
}

export default async function BulkProgressPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id, bulk: bulkId } = await params;
  if (!(await mayOperate(lang, id))) notFound();
  const [wanted, after] = await Promise.all([queryValue(searchParams, "status"), queryValue(searchParams, "after")]);
  const status = behind(wanted);
  const { bulk, stations } = await getBulkCommand(lang, id, bulkId, { status, after: after || undefined });
  const { all, done, queued, words, statuses } = progressOf(bulk.counts);
  const path = organisationPath(lang, id, `stations/bulk/${bulk.id}`);
  const some = { ...(status && { status: wanted }) };
  const more = new URLSearchParams({ ...some, after: stations.at(-1)?.station_id ?? "" });
  const chipClass = "block rounded-full hover:bg-hover [&:hover>span]:bg-hover aria-[current]:ring-2 aria-[current]:ring-link";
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
          <li>
            <Link href={path} aria-current={!status || undefined} className={`${chipClass} border border-line px-2.5 py-0.5 text-sm`}>
              {t.bulk.everyone}
            </Link>
          </li>
          {statuses.map(([status, count]) => (
            <li key={status}>
              <Link href={`${path}?status=${status}`} aria-current={status === wanted || undefined} className={chipClass}>
                <State tone={STATUS_TONES[status]}>
                  <span className="tabular-nums">{count}</span> {t.bulk.statuses[status]}
                </State>
              </Link>
            </li>
          ))}
        </ul>
      </section>
      {stations.length === 0 && <p className="text-muted">{t.bulk.noneSoFar}</p>}
      <ul className={`${cardClass} divide-y divide-line empty:hidden`}>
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
      {(after || stations.length === BULK_PAGE) && (
        <div className="flex flex-wrap gap-3">
          {after && (
            <Link href={`${path}?${new URLSearchParams(some)}`} className={buttonClass("secondary", "sm")}>
              {t.bulk.first}
            </Link>
          )}
          {stations.length === BULK_PAGE && (
            <Link href={`${path}?${more}`} className={buttonClass("secondary", "sm")}>
              {t.bulk.more}
            </Link>
          )}
        </div>
      )}
    </div>
  );
}
