import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { organisationPath } from "@/lib/organisations";
import { listModelSettings, modelPath } from "@/lib/station-settings";
import { mayOperate } from "@/lib/stations";
import { Live } from "../../../../live";
import { localeOf } from "../../../../locale";
import { buttonClass, cardClass } from "../../../../styles";
import { Counts } from "../../../setting-parts";
import { Back } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/settings">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).stationSettings.title };
}

export default async function StationSettingsPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const s = t.stationSettings;
  const { organisation: id } = await params;
  if (!(await mayOperate(lang, id))) notFound();
  const models = await listModelSettings(lang, id);
  return (
    <div className="flex flex-col gap-8">
      <Live />
      <Back href={organisationPath(lang, id, "stations")}>{t.stations.title}</Back>
      <div className="flex max-w-prose flex-col gap-1">
        <h1 className="text-xl font-semibold tracking-tight">{s.title}</h1>
        <p className="text-muted">{s.intro}</p>
      </div>
      {models.length === 0 && <p className="text-muted">{s.none}</p>}
      <ul className="grid gap-4 empty:hidden sm:grid-cols-2">
        {models.map(({ vendor, model, stations, settings }) => (
          <li key={JSON.stringify([vendor, model])} className={`${cardClass} flex flex-col gap-4 p-5`}>
            <div>
              <h2 className="font-semibold tracking-tight wrap-anywhere">{model}</h2>
              <p className="text-sm text-muted wrap-anywhere">
                {vendor} · {stations === 1 ? t.firmware.oneStation : fill(t.firmware.stations, { count: String(stations) })}
              </p>
            </div>
            {settings.length > 0 && (
              <ul className="flex flex-col gap-3 text-sm">
                {settings.map((setting) => (
                  <li key={setting.name} className="flex flex-col gap-1.5">
                    <span className="font-medium wrap-anywhere">{setting.name}</span>
                    <Counts t={t} setting={setting} />
                  </li>
                ))}
              </ul>
            )}
            <div className="mt-auto">
              <Link href={modelPath(lang, id, vendor, model)} aria-label={`${settings.length ? s.open : s.setUp}: ${model}`} className={buttonClass("secondary", "sm")}>
                {settings.length ? s.open : s.setUp}
              </Link>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
