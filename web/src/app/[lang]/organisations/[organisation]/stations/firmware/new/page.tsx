import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getDictionary } from "@/i18n/dictionaries";
import { listFirmware } from "@/lib/firmware";
import { organisationPath } from "@/lib/organisations";
import { mayOperate } from "@/lib/stations";
import { Fresh } from "../../../../../fresh";
import { localeOf, queryValue } from "../../../../../locale";
import { StartFirmwareForm } from "../../../../firmware-forms";
import { Back } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/firmware/new">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).firmware.add };
}

export default async function NewFirmwarePage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id } = await params;
  if (!(await mayOperate(lang, id))) notFound();
  const [vendor, model] = await Promise.all([queryValue(searchParams, "vendor"), queryValue(searchParams, "model")]);
  const { models } = await listFirmware(lang, id);
  const choices = models.map(({ vendor, model }) => ({ value: JSON.stringify([vendor, model]), label: `${vendor} ${model}` }));
  const chosen = choices.find(({ value }) => value === JSON.stringify([vendor, model])) ?? choices[0];
  return (
    <div className="flex max-w-md flex-col gap-6">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "stations/firmware")}>{t.firmware.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight">{t.firmware.add}</h1>
        <p className="text-muted">{chosen ? t.firmware.addText : t.firmware.none}</p>
      </div>
      {chosen && (
        <Fresh>
          <StartFirmwareForm t={t} lang={lang} organisation={id} models={choices} chosen={chosen.value} />
        </Fresh>
      )}
    </div>
  );
}
