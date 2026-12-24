import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { FIRMWARE_PAGE, getFirmwareCampaign } from "@/lib/firmware";
import { isOver, progressOf, UPDATE_TONES, updateStatus } from "@/lib/firmware-progress";
import { organisationPath } from "@/lib/organisations";
import { mayOperate } from "@/lib/stations";
import { Live } from "../../../../../live";
import { LocalTime } from "../../../../../local-time";
import { localeOf, queryValue } from "../../../../../locale";
import { buttonClass, cardClass, linkClass } from "../../../../../styles";
import { ChangeFirmwareButton, StopFirmwareButton } from "../../../../firmware-forms";
import { Back, Rows, State } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/firmware/[campaign]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).firmware.title };
}

export default async function FirmwareCampaignPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const f = t.firmware;
  const { organisation: id, campaign: campaignId } = await params;
  if (!(await mayOperate(lang, id))) notFound();
  const [wanted, skipped] = await Promise.all([queryValue(searchParams, "status"), queryValue(searchParams, "skip")]);
  const status = updateStatus(wanted);
  const skip = /^\d{1,5}$/.test(skipped) ? Number(skipped) : 0;
  const { campaign, stations } = await getFirmwareCampaign(lang, id, campaignId, { status, skip });
  const { all, done, failed, words, statuses } = progressOf(campaign.counts);
  const over = isOver(campaign);
  const path = organisationPath(lang, id, `stations/firmware/${campaign.id}`);
  const some = { ...(status && { status }) };
  const more = new URLSearchParams({ ...some, skip: String(skip + FIRMWARE_PAGE) });
  const buttons = { t, lang, organisation: id, campaign: campaign.id };
  const chipClass = "block rounded-full hover:bg-hover [&:hover>span]:bg-hover aria-[current]:ring-2 aria-[current]:ring-link";
  const tryAgain = failed > 0 && <ChangeFirmwareButton {...buttons} change="try_again" />;
  const share = (count: number) => ({ width: `${all ? (count / all) * 100 : 0}%` });
  return (
    <div className="flex flex-col gap-6">
      <Live />
      <Back href={organisationPath(lang, id, "stations/firmware")}>{f.title}</Back>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="text-xl font-semibold tracking-tight wrap-anywhere">{fill(f.campaign, { version: campaign.version, model: campaign.model })}</h1>
          <p className="text-muted">
            {campaign.started_by ?? t.history.someone} · <LocalTime lang={lang} at={campaign.created_at} />
          </p>
        </div>
        {over ? (
          !campaign.stopped_at && tryAgain
        ) : (
          <div className="flex flex-wrap gap-2">
            {campaign.paused_at ? <ChangeFirmwareButton {...buttons} change="go_on" main /> : <ChangeFirmwareButton {...buttons} change="pause" />}
            {tryAgain}
            <StopFirmwareButton {...buttons} />
          </div>
        )}
      </div>
      {campaign.paused_for === "failures" && <p className="rounded-lg bg-danger-soft px-4 py-3 text-danger">{f.pausedByFailures}</p>}
      <section className={`${cardClass} flex flex-col gap-4 p-5`}>
        <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
          <p className="font-medium tabular-nums">{fill(f.done, words)}</p>
          <p className="text-sm text-muted tabular-nums">
            {campaign.finished_at && f.finished}
            {campaign.stopped_at && f.stopped}
            {!over && fill(f.wave, { wave: String(campaign.wave + 1), waves: String(campaign.waves.length) })}
            {campaign.paused_for === "person" && ` · ${f.pausedByPerson}`}
            {campaign.next_wave_at && !campaign.paused_at && (
              <>
                {" · "}
                {f.nextWave} <LocalTime lang={lang} at={campaign.next_wave_at} />
              </>
            )}
          </p>
        </div>
        <div role="progressbar" aria-label={f.progress} aria-valuemin={0} aria-valuemax={all} aria-valuenow={done} className="flex h-2 gap-0.5 overflow-hidden rounded-full bg-line">
          <div className="h-full bg-primary transition-[width] duration-500 ease-out" style={share(done)} />
          <div className="h-full bg-danger transition-[width] duration-500 ease-out" style={share(failed)} />
        </div>
        <ul className="flex flex-wrap gap-2">
          <li>
            <Link href={path} aria-current={!status || undefined} className={`${chipClass} border border-line px-2.5 py-0.5 text-sm`}>
              {t.bulk.everyone}
            </Link>
          </li>
          {statuses.map(([each, count]) => (
            <li key={each}>
              <Link href={`${path}?status=${each}`} aria-current={each === status || undefined} className={chipClass}>
                <State tone={UPDATE_TONES[each]}>
                  <span className="tabular-nums">{count}</span> {f.statuses[each]}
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
              <span className="block text-sm text-muted wrap-anywhere">
                {station.site}
                {station.firmware_version && ` · ${fill(f.has, { version: station.firmware_version })}`}
              </span>
              {station.failure && (
                <span className="block text-sm text-danger wrap-anywhere">
                  {f.failures[station.failure]}
                  {station.answer && ` (${station.answer})`}
                </span>
              )}
            </span>
            <State tone={UPDATE_TONES[station.status]}>{f.statuses[station.status]}</State>
          </li>
        ))}
      </ul>
      {(skip > 0 || stations.length === FIRMWARE_PAGE) && (
        <div className="flex flex-wrap gap-3">
          {skip > 0 && (
            <Link href={`${path}?${new URLSearchParams(some)}`} className={buttonClass("secondary", "sm")}>
              {t.bulk.first}
            </Link>
          )}
          {stations.length === FIRMWARE_PAGE && (
            <Link href={`${path}?${more}`} className={buttonClass("secondary", "sm")}>
              {t.bulk.more}
            </Link>
          )}
        </div>
      )}
      <Rows
        rows={[
          [f.model, `${campaign.vendor} ${campaign.model}`],
          [f.address, campaign.address],
          [f.waves, campaign.waves.join(", ")],
          [f.waitHours, String(campaign.wait_hours)],
          [f.mostFailures, String(campaign.most_failures)],
        ]}
      />
    </div>
  );
}
