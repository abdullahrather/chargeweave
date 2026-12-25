import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { StationCertificate } from "@/lib/api/client";
import { organisationPath, permissionsOf } from "@/lib/organisations";
import { getPlugAndCharge } from "@/lib/plug-and-charge";
import { day } from "@/lib/units";
import { Live } from "../../../../live";
import { localeOf } from "../../../../locale";
import { buttonClass, cardClass, linkClass } from "../../../../styles";
import { TurnOffButton, TurnOnForm } from "../../../plug-and-charge-forms";
import { Back, State } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/plug-and-charge">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).plugAndCharge.title };
}

export default async function PlugAndChargePage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const p = t.plugAndCharge;
  const { organisation: id } = await params;
  const may = await permissionsOf(lang, id);
  if (!may("network.manage")) notFound();
  const { root, stations } = await getPlugAndCharge(lang, id);
  const heading = "text-lg font-semibold tracking-tight";
  return (
    <div className="flex max-w-3xl flex-col gap-10">
      <Live />
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "stations")}>{t.stations.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{p.title}</h1>
        <p className="max-w-2xl text-muted">{p.intro}</p>
        <p className="max-w-2xl text-muted">{p.own}</p>
      </div>
      {!root ? (
        <TurnOnForm t={t} lang={lang} organisation={id} />
      ) : (
        <>
          <section className="flex flex-col gap-3">
            <h2 className={heading}>{p.stations}</h2>
            {stations.length === 0 && <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{p.none}</p>}
            <ul className={`${cardClass} divide-y divide-line empty:hidden`}>
              {stations.map((station) => (
                <li key={station.station_id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 px-5 py-3.5">
                  <div className="flex min-w-0 flex-col">
                    <Link href={organisationPath(lang, id, `stations/${station.station_id}`)} className={`${linkClass} wrap-anywhere`}>
                      {station.station}
                    </Link>
                    {station.until && <span className="text-sm text-muted">{fill(p.until, { day: day(lang, station.until) })}</span>}
                    {station.refused && (
                      <span className="text-sm text-danger wrap-anywhere">
                        {p.refused[station.refused]} ({station.answer})
                      </span>
                    )}
                  </div>
                  <StateOf p={p} station={station} />
                </li>
              ))}
            </ul>
          </section>
          <section className="flex flex-col gap-4">
            <h2 className={heading}>{p.root}</h2>
            <p className="text-muted">{p.rootText}</p>
            <dl className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-[auto_minmax(0,1fr)]">
              <dt className="text-muted">{p.ends}</dt>
              <dd>{day(lang, root.until)}</dd>
              <dt className="text-muted">{p.fingerprint}</dt>
              <dd className="font-mono wrap-anywhere">{root.fingerprint}</dd>
            </dl>
            <div className="flex flex-wrap gap-3">
              <a href={`data:application/x-pem-file,${encodeURIComponent(root.pem)}`} download="v2g-root.pem" className={buttonClass("secondary", "sm")}>
                {p.download}
              </a>
              <TurnOffButton t={t} lang={lang} organisation={id} />
            </div>
          </section>
          {may("fleet.manage") && (
            <section className="flex flex-col items-start gap-3">
              <h2 className={heading}>{p.contracts}</h2>
              <p className="text-muted">{p.contractsText}</p>
              <Link href={organisationPath(lang, id, "cards")} className={linkClass}>
                {p.toCards}
              </Link>
            </section>
          )}
        </>
      )}
    </div>
  );
}

function StateOf({ p, station }: { p: Dictionary["plugAndCharge"]; station: StationCertificate }) {
  if (station.refused) return <State tone="danger">{p.states.refused}</State>;
  if (station.until) return <State tone="free">{p.states.ready}</State>;
  return <State tone="off">{p.states.waiting}</State>;
}
