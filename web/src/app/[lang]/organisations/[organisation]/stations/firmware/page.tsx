import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { FirmwareCampaign } from "@/lib/api/client";
import { listFirmware } from "@/lib/firmware";
import { isOver, progressOf } from "@/lib/firmware-progress";
import { organisationPath } from "@/lib/organisations";
import { mayOperate } from "@/lib/stations";
import { Live } from "../../../../live";
import { LocalTime } from "../../../../local-time";
import { localeOf } from "../../../../locale";
import { buttonClass, cardClass, linkClass } from "../../../../styles";
import { Back, State } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/firmware">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).firmware.title };
}

export default async function FirmwarePage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const f = t.firmware;
  const { organisation: id } = await params;
  if (!(await mayOperate(lang, id))) notFound();
  const { models, campaigns } = await listFirmware(lang, id);
  const page = (path: string) => organisationPath(lang, id, `stations/firmware/${path}`);
  return (
    <div className="flex flex-col gap-8">
      <Live />
      <Back href={organisationPath(lang, id, "stations")}>{t.stations.title}</Back>
      <div className="flex max-w-prose flex-col gap-1">
        <h1 className="text-xl font-semibold tracking-tight">{f.title}</h1>
        <p className="text-muted">{f.intro}</p>
      </div>
      {models.length === 0 && <p className="text-muted">{f.none}</p>}
      <ul className="grid gap-4 empty:hidden sm:grid-cols-2">
        {models.map(({ vendor, model, versions }) => {
          const running = campaigns.find((campaign) => campaign.vendor === vendor && campaign.model === model && !isOver(campaign));
          const all = versions.reduce((sum, { stations }) => sum + stations, 0);
          return (
            <li key={JSON.stringify([vendor, model])} className={`${cardClass} flex flex-col gap-4 p-5`}>
              <div>
                <h2 className="font-semibold tracking-tight wrap-anywhere">{model}</h2>
                <p className="text-sm text-muted wrap-anywhere">
                  {vendor} · {all === 1 ? f.oneStation : fill(f.stations, { count: String(all) })}
                </p>
              </div>
              <dl className="flex flex-col gap-1.5 text-sm">
                {versions.map(({ version, stations }) => (
                  <div key={version ?? ""} className="flex items-baseline justify-between gap-4">
                    <dt className="min-w-0 wrap-anywhere">{version ?? f.unknownVersion}</dt>
                    <dd className="text-muted tabular-nums">{stations}</dd>
                  </div>
                ))}
              </dl>
              <div className="mt-auto">
                {running ? (
                  <Link href={page(running.id)} aria-label={`${f.running}: ${model}`} className={buttonClass("secondary", "sm")}>
                    {f.running}
                  </Link>
                ) : (
                  <Link href={page(`new?${new URLSearchParams({ vendor, model })}`)} aria-label={`${f.update}: ${model}`} className={buttonClass("secondary", "sm")}>
                    {f.update}
                  </Link>
                )}
              </div>
            </li>
          );
        })}
      </ul>
      {campaigns.length > 0 && (
        <section className="flex flex-col gap-3">
          <h2 className="text-lg font-semibold tracking-tight">{f.campaigns}</h2>
          <ul className={`${cardClass} divide-y divide-line`}>
            {campaigns.map((campaign) => (
              <li key={campaign.id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 px-5 py-3.5">
                <span className="min-w-0">
                  <Link href={page(campaign.id)} className={`${linkClass} wrap-anywhere`}>
                    {fill(f.campaign, { version: campaign.version, model: campaign.model })}
                  </Link>
                  <span className="block text-sm text-muted">
                    {fill(f.done, progressOf(campaign.counts).words)} · {campaign.started_by ?? t.history.someone} · <LocalTime lang={lang} at={campaign.created_at} />
                  </span>
                </span>
                <StateOf f={f} campaign={campaign} />
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function StateOf({ f, campaign }: { f: Dictionary["firmware"]; campaign: FirmwareCampaign }) {
  if (campaign.finished_at) return <State tone="free">{f.finished}</State>;
  if (campaign.stopped_at) return <State tone="off">{f.stopped}</State>;
  if (campaign.paused_at) return <State tone={campaign.paused_for === "failures" ? "danger" : "off"}>{f.pausedByPerson}</State>;
  return <State tone="active">{fill(f.wave, { wave: String(campaign.wave + 1), waves: String(campaign.waves.length) })}</State>;
}
