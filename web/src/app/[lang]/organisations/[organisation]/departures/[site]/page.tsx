import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Readiness } from "@/lib/api/client";
import { organisationPath } from "@/lib/organisations";
import type { Tone } from "@/lib/station-state";
import { getSite } from "@/lib/stations";
import { energy, percent } from "@/lib/units";
import { getReadiness } from "@/lib/vehicles";
import { Live } from "../../../../live";
import { LocalTime } from "../../../../local-time";
import { localeOf } from "../../../../locale";
import { cardClass, linkClass } from "../../../../styles";
import { Count } from "../../../count";
import { Back, Battery, State } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/departures/[site]">;

const TONES: Record<Readiness["state"], Tone> = { ready: "free", on_track: "active", at_risk: "danger", unknown: "busy", away: "off" };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const lang = await localeOf(params);
  const { organisation, site } = await params;
  return { title: fill(getDictionary(lang).departures.of, { name: (await getSite(lang, organisation, site)).name }) };
}

export default async function DeparturesPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const d = t.departures;
  const { organisation: id, site: siteId } = await params;
  const [site, board] = await Promise.all([getSite(lang, id, siteId), getReadiness(lang, id, siteId)]);
  const count = (state: Readiness["state"]) => board.filter((one) => one.state === state).length;
  return (
    <div className="flex flex-col gap-8">
      <Live />
      <div className="flex max-w-2xl flex-col gap-3">
        <Back href={organisationPath(lang, id, "vehicles")}>{t.vehicles.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{fill(d.of, { name: site.name })}</h1>
        <p className="text-muted">{d.intro}</p>
      </div>
      {board.length > 0 ? (
        <>
          <dl className={`${cardClass} grid grid-cols-2 gap-px overflow-hidden bg-line sm:grid-cols-4`}>
            <Count label={d.states.at_risk} value={count("at_risk")} dot="bg-danger" />
            <Count label={d.states.on_track} value={count("on_track")} dot="bg-primary" />
            <Count label={d.states.ready} value={count("ready")} dot="bg-success" />
            <Count label={d.states.away} value={count("away")} dot="bg-muted" />
          </dl>
          <ul className={`${cardClass} divide-y divide-line`}>
            {board.map((one) => (
              <Row key={one.vehicle_id} {...{ t, lang, one }} organisation={id} />
            ))}
          </ul>
        </>
      ) : (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{d.none}</p>
      )}
    </div>
  );
}

function Row({ t, lang, organisation, one }: { t: Dictionary; lang: Locale; organisation: string; one: Readiness }) {
  const d = t.departures;
  const page = (name: string) => organisationPath(lang, organisation, name);
  return (
    <li className="flex flex-wrap items-center gap-x-6 gap-y-3 px-5 py-4">
      <div className="flex min-w-0 flex-1 basis-64 items-center gap-4">
        <Battery t={t} lang={lang} session={one.session_id ? one : null} />
        <div className="min-w-0">
          <Link href={page(`vehicles/${one.vehicle_id}`)} className="font-medium underline-offset-4 wrap-anywhere hover:underline">
            {one.vehicle}
          </Link>
          {one.session_id && (
            <p className="text-sm text-muted wrap-anywhere">
              {t.vehicles.chargingAt}{" "}
              <Link href={page(`sessions/${one.session_id}`)} className={linkClass}>
                {one.station}
              </Link>
            </p>
          )}
        </div>
      </div>
      <div className="flex flex-col text-sm sm:w-48">
        {one.leaves_at ? (
          <>
            <span className="text-muted">{t.timetable.leaves}</span>
            <span className="font-semibold tabular-nums">
              <LocalTime lang={lang} at={one.leaves_at} />
            </span>
            {one.percent !== null && <span className="text-muted">{fill(d.toPercent, { percent: percent(lang, one.percent) })}</span>}
          </>
        ) : (
          <span className="text-muted">{d.noDeparture}</span>
        )}
      </div>
      <div className="flex flex-col items-start gap-1.5 sm:w-56">
        <State tone={TONES[one.state]}>{d.states[one.state]}</State>
        <p className="text-sm text-muted empty:hidden">
          {one.state === "at_risk" && fill(d.short, { energy: energy(lang, one.short_kwh * 1000) })}
          {one.ready_at && (
            <>
              {d.readyAt} <LocalTime lang={lang} at={one.ready_at} />
            </>
          )}
        </p>
        {one.comes_first && <p className="text-sm text-muted">{d.comesFirst}</p>}
        {one.level_unknown && one.state !== "ready" && <p className="text-sm text-muted">{d.levelUnknown}</p>}
      </div>
    </li>
  );
}
