import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { organisationPath } from "@/lib/organisations";
import { commonSettings } from "@/lib/setting-state";
import { DIFFERENT_PAGE, listDifferentStations, listModelSettings, modelPath } from "@/lib/station-settings";
import { mayOperate } from "@/lib/stations";
import { Fresh } from "../../../../../fresh";
import { Live } from "../../../../../live";
import { localeOf, queryValue } from "../../../../../locale";
import { buttonClass, cardClass, linkClass } from "../../../../../styles";
import { SetAllBackButton, SetBackButton, SettingsEditor } from "../../../../setting-forms";
import { Counts, Settings } from "../../../../setting-parts";
import { Back } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/settings/model">;

export async function generateMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const { stationSettings } = getDictionary(await localeOf(params));
  return { title: fill(stationSettings.of, { model: (await queryValue(searchParams, "model")) ?? "" }) };
}

export default async function ModelSettingsPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const s = t.stationSettings;
  const { organisation: id } = await params;
  if (!(await mayOperate(lang, id))) notFound();
  const [vendor, name, changing, after] = await Promise.all(["vendor", "model", "change", "skip"].map((key) => queryValue(searchParams, key)));
  const model = (await listModelSettings(lang, id)).find((one) => one.vendor === vendor && one.model === name);
  if (!model) notFound();
  const { settings } = model;
  const path = modelPath(lang, id, model.vendor, model.model);
  const all = organisationPath(lang, id, "stations/settings");
  const common = { t, lang, organisation: id, vendor: model.vendor, model: model.model };
  const editing = Boolean(changing) || settings.length === 0;
  const skip = Number(after) > 0 ? Math.floor(Number(after)) : 0;
  const different = editing ? [] : await listDifferentStations(lang, id, { vendor: model.vendor, model: model.model, skip });
  return (
    <div className="flex flex-col gap-8">
      <Live />
      <div className="flex flex-col gap-3">
        <Back href={all}>{s.title}</Back>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-xl font-semibold tracking-tight wrap-anywhere">{fill(s.of, { model: model.model })}</h1>
            <p className="text-muted wrap-anywhere">
              {model.vendor} · {model.stations === 1 ? t.firmware.oneStation : fill(t.firmware.stations, { count: String(model.stations) })}
              {model.ocpp_versions.length > 0 && ` · OCPP ${model.ocpp_versions.join(", ")}`}
            </p>
          </div>
          {!editing && (
            <Link href={`${path}&change=yes`} className={buttonClass("secondary", "sm")}>
              {s.change}
            </Link>
          )}
        </div>
      </div>
      {editing ? (
        <section className="flex max-w-3xl flex-col gap-5">
          <div className="flex max-w-prose flex-col gap-2 text-muted">
            <p>{s.editText}</p>
            {model.ocpp_versions.includes("2.0.1") && <p>{s.names201}</p>}
          </div>
          <Fresh>
            <SettingsEditor {...common} settings={settings.map(({ name, value }) => ({ name, value }))} common={commonSettings(model.ocpp_versions)} back={settings.length ? path : all} />
          </Fresh>
        </section>
      ) : (
        <>
          <ul className={`${cardClass} divide-y divide-line`}>
            {settings.map((setting) => (
              <li key={setting.name} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 px-5 py-3.5">
                <span className="min-w-0">
                  <span className="block font-medium wrap-anywhere">{setting.name}</span>
                  <span className="block text-sm text-muted wrap-anywhere">{fill(s.shouldBe, { value: setting.value || s.empty })}</span>
                  {setting.others.map(({ value, stations }) => (
                    <span key={JSON.stringify(value)} className="block text-sm text-muted wrap-anywhere">
                      {fill(s.other, { value: value === null ? s.states.untold : value || s.empty, count: String(stations) })}
                    </span>
                  ))}
                </span>
                <Counts t={t} setting={setting} />
              </li>
            ))}
          </ul>
          <section className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <h2 className="text-lg font-semibold tracking-tight">{s.stations}</h2>
              {(different.length > 1 || skip > 0) && <SetAllBackButton {...common} />}
            </div>
            {different.length === 0 && <p className="text-muted">{settings.some(({ not_read }) => not_read) ? s.noneYet : s.noneDifferent}</p>}
            <ul className={`${cardClass} divide-y divide-line empty:hidden`}>
              {different.map((station) => (
                <li key={station.station_id} className="flex flex-col gap-3 px-5 py-4">
                  <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
                    <span className="min-w-0">
                      <Link href={organisationPath(lang, id, `stations/${station.station_id}`)} className={`${linkClass} wrap-anywhere`}>
                        {station.name}
                      </Link>
                      <span className="block text-sm text-muted wrap-anywhere">
                        {station.site}
                        {!station.online && ` · ${t.stations.offline}`}
                      </span>
                    </span>
                    <SetBackButton {...common} station={station.station_id} name={station.name} />
                  </div>
                  <Settings t={t} settings={station.different} online={station.online} />
                </li>
              ))}
            </ul>
            <div className="flex gap-3 empty:hidden">
              {skip > 0 && (
                <Link href={`${path}&skip=${Math.max(skip - DIFFERENT_PAGE, 0)}`} className={buttonClass("secondary", "sm")}>
                  {s.previous}
                </Link>
              )}
              {different.length === DIFFERENT_PAGE && (
                <Link href={`${path}&skip=${skip + DIFFERENT_PAGE}`} className={buttonClass("secondary", "sm")}>
                  {s.next}
                </Link>
              )}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
