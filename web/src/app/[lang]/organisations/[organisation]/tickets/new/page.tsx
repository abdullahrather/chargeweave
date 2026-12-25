import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { fill, getDictionary } from "@/i18n/dictionaries";
import { listInvestigations } from "@/lib/assistant";
import { listChecklists } from "@/lib/checklists";
import { organisationPath, permissionsOf } from "@/lib/organisations";
import { listSites, listStations } from "@/lib/stations";
import { listWorkers } from "@/lib/tickets";
import { localeOf, queryValue } from "../../../../locale";
import { Back } from "../../../station-parts";
import { NewTicketForm, type Place } from "../../../ticket-forms";

type Props = PageProps<"/[lang]/organisations/[organisation]/tickets/new">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: getDictionary(await localeOf(params)).tickets.add };
}

export default async function NewTicketPage({ params, searchParams }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const w = t.tickets;
  const { organisation: id } = await params;
  const [alarm, station, name, report] = await Promise.all(["alarm", "station", "for", "report"].map((name) => queryValue(searchParams, name)));
  const [may, workers, sites, stations, checklists] = await Promise.all([permissionsOf(lang, id), listWorkers(lang, id), listSites(lang, id), listStations(lang, id), listChecklists(lang, id)]);
  if (!may("tickets.work")) notFound();
  // What the assistant suggests, for the person to change.
  const reports = alarm && report && may("stations.operate") ? await listInvestigations(lang, id, { alarm_id: alarm }) : [];
  const draft = reports.find((one) => one.id === report)?.report.ticket;
  const places: Place[] = alarm
    ? [{ value: `alarm:${alarm}`, name: name ?? "" }]
    : sites.flatMap((site) => [
        { value: `site:${site.id}`, name: fill(w.wholeSite, { site: site.name }) },
        ...stations.filter((one) => one.site_id === site.id).map((one) => ({ value: `station:${one.id}`, name: `${one.name}, ${site.name}` })),
      ]);
  return (
    <div className="flex max-w-2xl flex-col gap-6">
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "tickets")}>{w.title}</Back>
        <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{alarm && name ? fill(w.addFor, { name }) : w.add}</h1>
      </div>
      {places.length > 0 ? (
        <NewTicketForm t={t} lang={lang} organisation={id} workers={workers} checklists={checklists} places={places} draft={draft} place={station ? `station:${station}` : undefined} />
      ) : (
        <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{t.stations.none}</p>
      )}
    </div>
  );
}
