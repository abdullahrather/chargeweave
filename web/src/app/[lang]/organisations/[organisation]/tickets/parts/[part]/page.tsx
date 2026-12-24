import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { organisationPath } from "@/lib/organisations";
import { listPartMovements, listPartPlaces, listParts, MOVEMENTS_PAGE } from "@/lib/parts";
import { mayOperate, mayWork } from "@/lib/stations";
import { Fresh } from "../../../../../fresh";
import { LocalTime } from "../../../../../local-time";
import { localeOf, queryValue } from "../../../../../locale";
import { buttonClass, linkClass } from "../../../../../styles";
import { DeletePartButton, MovePartForm, PartForm } from "../../../../part-forms";
import { Back, Rows, State } from "../../../../station-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/tickets/parts/[part]">;

const heading = "text-lg font-semibold tracking-tight";

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).parts.title };
}

export default async function PartPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const p = t.parts;
  const { organisation: id, part: partId } = await params;
  const skip = Math.min(100_000, Number(/^\d+$/.exec((await queryValue(searchParams, "skip")) ?? "")?.[0] ?? 0));
  const [parts, places, worker, operator] = await Promise.all([listParts(lang, id), listPartPlaces(lang, id), mayWork(lang, id), mayOperate(lang, id)]);
  const part = parts.find(({ id }) => id === partId);
  if (!part) notFound();
  const movements = await listPartMovements(lang, id, part.id, skip);
  const page = (name: string) => organisationPath(lang, id, `tickets${name}`);
  const here = page(`/parts/${part.id}`);
  const nameOf = new Map(places.map((place) => [place.id, place.name]));
  const signed = new Intl.NumberFormat(lang, { signDisplay: "always" });
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-3">
        <Back href={page("/parts")}>{p.title}</Back>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex min-w-0 flex-col gap-1">
            <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{part.name}</h1>
            {part.number && <p className="text-muted wrap-anywhere">{part.number}</p>}
          </div>
          {operator && <DeletePartButton t={t} lang={lang} organisation={id} part={part} />}
        </div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <p className="font-medium">{fill(p.left, { count: String(part.count) })}</p>
          {part.running_out && <State tone="danger">{p.runningOut}</State>}
        </div>
        {part.stock.some(({ count }) => count < 0) && <p className="text-danger">{p.countAgain}</p>}
      </div>
      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="flex min-w-0 flex-col gap-10">
          {part.stock.length > 0 && <Rows rows={part.stock.map(({ place_id, count }) => [nameOf.get(place_id) ?? "", String(count)])} />}
          <section className="flex flex-col gap-4">
            <h2 className={heading}>{p.story}</h2>
            {movements.length > 0 ? (
              <ol className="divide-y divide-line">
                {movements.map((moved) => (
                  <li key={moved.id} className="flex flex-col gap-0.5 py-3 first:pt-0">
                    <p className="text-sm text-muted">
                      {moved.by ?? t.history.someone} · <LocalTime lang={lang} at={moved.at} />
                    </p>
                    <p className="wrap-anywhere">
                      {fill(p.told[moved.kind], {
                        count: String(Math.abs(moved.change)),
                        change: signed.format(moved.change),
                        place: moved.place,
                        to: moved.to_place ?? "",
                      })}
                      {moved.ticket_id && (
                        <>
                          {" · "}
                          <Link href={page(`/${moved.ticket_id}`)} className={linkClass}>
                            {fill(t.tickets.one, { number: String(moved.ticket_number) })}
                          </Link>
                        </>
                      )}
                    </p>
                    {moved.note && <p className="text-sm wrap-anywhere">{moved.note}</p>}
                  </li>
                ))}
              </ol>
            ) : (
              <p className="text-muted">{p.nothing}</p>
            )}
            <div className="flex flex-wrap gap-3 empty:hidden">
              {skip > 0 && (
                <Link href={here} className={buttonClass("secondary", "sm")}>
                  {p.first}
                </Link>
              )}
              {movements.length === MOVEMENTS_PAGE && (
                <Link href={`${here}?skip=${skip + MOVEMENTS_PAGE}`} className={buttonClass("secondary", "sm")}>
                  {p.before}
                </Link>
              )}
            </div>
          </section>
        </div>
        {worker && (
          <div className="flex min-w-0 flex-col gap-8">
            <Fresh>
              <section className="flex flex-col gap-4">
                <h2 className={heading}>{p.move}</h2>
                {places.length > 0 ? <MovePartForm t={t} lang={lang} organisation={id} part={part.id} places={places} /> : <p className="text-muted">{p.noPlaces}</p>}
              </section>
              {operator && (
                <details>
                  <summary className="w-fit cursor-pointer text-sm font-medium text-link underline-offset-4 hover:underline">{p.change}</summary>
                  <div className="mt-4">
                    <PartForm t={t} lang={lang} organisation={id} part={part} />
                  </div>
                </details>
              )}
            </Fresh>
          </div>
        )}
      </div>
    </div>
  );
}
