import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { organisationPath } from "@/lib/organisations";
import { listPartPlaces, listParts } from "@/lib/parts";
import { mayOperate } from "@/lib/stations";
import { Fresh } from "../../../../fresh";
import { localeOf } from "../../../../locale";
import { buttonClass, cardClass, linkClass } from "../../../../styles";
import { AddPlaceForm, PlaceForm } from "../../../part-forms";
import { Back, State } from "../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/tickets/parts">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).parts.title };
}

export default async function PartsPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const p = t.parts;
  const { organisation: id } = await params;
  const [parts, places, operator] = await Promise.all([listParts(lang, id), listPartPlaces(lang, id), mayOperate(lang, id)]);
  const page = (name: string) => organisationPath(lang, id, `tickets${name}`);
  const nameOf = new Map(places.map((place) => [place.id, place.name]));
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-3">
        <Back href={page("")}>{t.tickets.title}</Back>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h1 className="text-xl font-semibold tracking-tight">{p.title}</h1>
            <p className="max-w-2xl text-muted">{p.intro}</p>
          </div>
          {operator && (
            <Link href={page("/parts/new")} className={buttonClass(parts.length > 0 ? "secondary" : "primary", "sm")}>
              {p.add}
            </Link>
          )}
        </div>
      </div>
      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        {parts.length > 0 ? (
          <ul className={`${cardClass} divide-y divide-line`}>
            {parts.map((part) => (
              <li key={part.id} className="flex flex-wrap items-start justify-between gap-x-6 gap-y-1 px-5 py-4">
                <div className="flex min-w-0 flex-1 basis-48 flex-col gap-0.5">
                  <p className="wrap-anywhere">
                    <Link href={page(`/parts/${part.id}`)} className={`${linkClass} font-medium`}>
                      {part.name}
                    </Link>
                    {part.number && <span className="text-sm text-muted"> · {part.number}</span>}
                  </p>
                  <p className="text-sm text-muted wrap-anywhere">
                    {part.stock.map(({ place_id, count }) => `${nameOf.get(place_id)}: ${count}`).join(" · ") || p.nowhere}
                  </p>
                  {part.stock.some(({ count }) => count < 0) && <p className="text-sm text-danger">{p.countAgain}</p>}
                </div>
                <div className="flex items-center gap-4">
                  {part.running_out && <State tone="danger">{p.runningOut}</State>}
                  <p className="font-medium tabular-nums">{fill(p.left, { count: String(part.count) })}</p>
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{p.none}</p>
        )}
        <section className="flex min-w-0 flex-col gap-4">
          <div className="flex flex-col gap-1">
            <h2 className="text-lg font-semibold tracking-tight">{p.places}</h2>
            <p className="text-sm text-muted">{p.placesText}</p>
          </div>
          {places.length > 0 && (
            <ul className={`${cardClass} divide-y divide-line`}>
              {places.map((place) => (
                <li key={place.id} className="px-5 py-3 wrap-anywhere">
                  {operator ? (
                    <details>
                      <summary className="cursor-pointer">{place.name}</summary>
                      <div className="py-3">
                        <PlaceForm key={place.name} t={t} lang={lang} organisation={id} place={place} />
                      </div>
                    </details>
                  ) : (
                    place.name
                  )}
                </li>
              ))}
            </ul>
          )}
          {operator && (
            <Fresh>
              <AddPlaceForm t={t} lang={lang} organisation={id} />
            </Fresh>
          )}
        </section>
      </div>
    </div>
  );
}
