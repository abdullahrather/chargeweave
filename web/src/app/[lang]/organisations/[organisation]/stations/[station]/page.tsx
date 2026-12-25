import type { Metadata } from "next";
import Link from "next/link";
import { fill, getDictionary, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { Reservation, Station } from "@/lib/api/client";
import { listCards } from "@/lib/cards";
import { organisationPath, permissionsOf } from "@/lib/organisations";
import type { Target } from "@/lib/station-actions";
import { isClosed, pointsOf, toneOf, type Point } from "@/lib/station-state";
import { listStationSettings } from "@/lib/station-settings";
import { gatewayAddress, getStation, listCircuits, listReservations, listSessions, listSites } from "@/lib/stations";
import { listTickets } from "@/lib/tickets";
import { energy, power } from "@/lib/units";
import { Fresh } from "../../../../fresh";
import { Live } from "../../../../live";
import { LocalTime } from "../../../../local-time";
import { localeOf } from "../../../../locale";
import { cardClass, linkClass } from "../../../../styles";
import { Commands, type CommandButton } from "../../../commands";
import { WiringForm } from "../../../circuit-forms";
import { Copy } from "../../../copy";
import { Reserving, type CardChoice } from "../../../reservation-forms";
import { SetBackButton } from "../../../setting-forms";
import { Settings } from "../../../setting-parts";
import { NewPasswordButton, OutletForm, RemoveStationButton, RenameStationForm } from "../../../station-forms";
import { Back, Battery, Online, Rows, Sessions, State } from "../../../station-parts";
import { Tickets } from "../../../ticket-parts";

type Props = PageProps<"/[lang]/organisations/[organisation]/stations/[station]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { organisation, station } = await params;
  return { title: (await getStation(await localeOf(params), organisation, station)).name };
}

export default async function StationPage({ params }: Props) {
  const lang = await localeOf(params);
  const t = getDictionary(lang);
  const { organisation: id, station: stationId } = await params;
  const [station, sites, ongoing, latest, reservations, tickets, may, settings] = await Promise.all([
    getStation(lang, id, stationId),
    listSites(lang, id),
    listSessions(lang, id, { station_id: stationId, ongoing: true, limit: 100 }),
    listSessions(lang, id, { station_id: stationId, limit: 10 }),
    listReservations(lang, id, { station_id: stationId }),
    listTickets(lang, id, { station_id: stationId }),
    permissionsOf(lang, id),
    listStationSettings(lang, id, stationId),
  ]);
  const [operating, managing, reserving] = [may("stations.operate"), may("network.manage"), may("fleet.manage")];
  const [circuits, allCards] = await Promise.all([
    managing ? listCircuits(lang, id, station.site_id) : [],
    reserving ? listCards(lang, id, { limit: 100 }) : [],
  ]);
  const cards = allCards.filter((card) => !card.blocked && !card.expired).map(({ id, label }) => ({ id, label }));
  const site = sites.find((site) => site.id === station.site_id);
  const target = { lang, organisation: id, station: station.id };
  const points = pointsOf(station, ongoing);
  const closed = isClosed(station);
  const heading = "text-lg font-semibold tracking-tight";
  const common = { t, lang, organisation: id, station: station.id, name: station.name };
  return (
    <div className="flex flex-col gap-8">
      <Live station={stationId} />
      <div className="flex flex-col gap-3">
        <Back href={organisationPath(lang, id, "stations")}>{t.stations.title}</Back>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere">{station.name}</h1>
          <Online t={t} station={station} />
        </div>
        {site && (
          <p className="text-muted wrap-anywhere">
            {site.name}, {site.address}
          </p>
        )}
        {station.online && operating && (
          <Commands
            t={t}
            target={target}
            buttons={[{ label: closed ? t.commands.reopen : t.commands.close, command: { kind: "set_availability", available: closed } }]}
            restart={{ station: station.name }}
          />
        )}
        {station.online && station.error && <p className="text-danger wrap-anywhere">{fill(t.stations.error, { error: station.error })}</p>}
      </div>
      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="flex min-w-0 flex-col gap-8">
          {!station.last_seen_at ? (
            <section className={`${cardClass} flex flex-col gap-5 p-6`}>
              <div className="flex flex-col gap-1">
                <h2 className={heading}>{t.stations.connect}</h2>
                <p className="text-muted">{t.stations.connectText}</p>
              </div>
              <Copy t={t} label={t.stations.address} value={gatewayAddress(id)} hint={t.stations.addressHint} />
              <Copy t={t} label={t.stations.identity} value={station.identity} />
            </section>
          ) : points.length > 0 ? (
            <ul className="grid gap-4 md:grid-cols-2">
              {points.map((point) => (
                <li key={point.evse}>
                  <PointCard
                    {...{ t, lang, station, point, cards }}
                    target={operating ? target : undefined}
                    reserving={reserving}
                    hidden={!may("business.see")}
                    reservation={reservations.find(({ evse }) => evse === point.evse)}
                  />
                </li>
              ))}
            </ul>
          ) : (
            <p className="rounded-xl border border-dashed border-line px-5 py-4 text-muted">{t.stations.noPoints}</p>
          )}
          {tickets.length > 0 && (
            <section className="flex flex-col gap-3">
              <h2 className={heading}>{t.tickets.title}</h2>
              <Tickets t={t} lang={lang} organisation={id} tickets={tickets} />
            </section>
          )}
          {settings.length > 0 && (
            <section className="flex flex-col gap-3">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <h2 className={heading}>{t.stationSettings.title}</h2>
                {managing && station.vendor && station.model && settings.some(({ same }) => same === false) && (
                  <SetBackButton t={t} lang={lang} organisation={id} vendor={station.vendor} model={station.model} station={station.id} name={station.name} />
                )}
              </div>
              <div className={`${cardClass} p-5`}>
                <Settings t={t} settings={settings} online={station.online} />
              </div>
            </section>
          )}
          {latest.length > 0 && (
            <section className="flex flex-col gap-3">
              <h2 className={heading}>{t.sessions.title}</h2>
              <Sessions t={t} lang={lang} organisation={id} sessions={latest} ofOneStation />
            </section>
          )}
        </div>
        <div className="flex min-w-0 flex-col gap-8">
          <section className="flex flex-col gap-3">
            <h2 className={heading}>{t.stations.details}</h2>
            <Details t={t} lang={lang} station={station} />
            {station.last_seen_at && (
              <Link href={organisationPath(lang, id, `stations/${station.id}/uptime`)} className={`${linkClass} self-start text-sm`}>
                {t.uptime.title}
              </Link>
            )}
            {operating && station.last_seen_at && (
              <Link href={organisationPath(lang, id, `stations/${station.id}/messages`)} className={`${linkClass} self-start text-sm`}>
                {t.messages.title}
              </Link>
            )}
            {may("tickets.work") && (
              <Link href={organisationPath(lang, id, `tickets/new?station=${station.id}`)} className={`${linkClass} self-start text-sm`}>
                {t.tickets.add}
              </Link>
            )}
            {points.length > 0 && (
              <Link href={organisationPath(lang, id, `stations/${station.id}/codes`)} className={`${linkClass} self-start text-sm`}>
                {t.guests.codes}
              </Link>
            )}
          </section>
          {managing && (
            <section className="flex flex-col gap-4">
              <h2 className={heading}>{t.circuits.connection}</h2>
              <Fresh>
                <WiringForm t={t} lang={lang} organisation={id} station={station} circuits={circuits} />
              </Fresh>
              <Link href={organisationPath(lang, id, `sites/${station.site_id}/circuits`)} className={`${linkClass} self-start text-sm`}>
                {t.circuits.title}
              </Link>
            </section>
          )}
          {managing && (
            <section className="flex flex-col gap-4">
              <h2 className={heading}>{t.publicMap.outlet}</h2>
              <Fresh>
                <OutletForm t={t} lang={lang} organisation={id} station={station} />
              </Fresh>
            </section>
          )}
          {managing && (
            <section className="flex flex-col gap-4">
              <h2 className={heading}>{t.stations.manage}</h2>
              <Fresh>
                <RenameStationForm {...common} />
                <div className="flex flex-wrap gap-2">
                  <NewPasswordButton {...common} />
                  <RemoveStationButton {...common} />
                </div>
              </Fresh>
            </section>
          )}
        </div>
      </div>
    </div>
  );
}

type PointProps = { t: Dictionary; lang: Locale; station: Station; point: Point; target?: Target; reserving: boolean; hidden: boolean; reservation?: Reservation; cards: CardChoice[] };

function PointCard({ t, lang, station, point, target, reserving, hidden, reservation, cards }: PointProps) {
  const { evse, status, connectors, session } = point;
  const several = connectors.length > 1;
  const works = status !== "unavailable" && status !== "faulted";
  const buttons: CommandButton[] = [
    ...(session
      ? [{ label: t.commands.stop, command: { kind: "stop", session_id: session.id } as const, main: true }]
      : works && status !== "reserved"
        ? [{ label: t.commands.start, command: { kind: "start", evse } as const, main: true }]
        : []),
    ...connectors.map(({ connector }) => ({
      label: several ? fill(t.commands.unlockOf, { number: String(connector) }) : t.commands.unlock,
      command: { kind: "unlock", evse, connector } as const,
    })),
  ];
  return (
    <section className={`${cardClass} flex h-full flex-col gap-4 p-5`}>
      <div className="flex items-center gap-4">
        <Battery t={t} lang={lang} session={session} />
        <div className="flex min-w-0 flex-col items-start gap-1.5">
          <h2 className="font-semibold tracking-tight">{fill(t.stations.point, { number: String(evse) })}</h2>
          {station.online ? <State tone={toneOf(status)}>{t.statuses[status]}</State> : <State tone="off">{t.stations.offline}</State>}
        </div>
      </div>
      {session && (
        <dl className="grid grid-cols-2 gap-3 text-sm">
          <Fact label={t.sessions.energy}>{session.energy_wh === null ? "–" : energy(lang, session.energy_wh)}</Fact>
          {session.returned_w ? (
            <Fact label={t.sessions.returnedPower}>{power(lang, session.returned_w)}</Fact>
          ) : (
            session.power_w !== null && <Fact label={t.sessions.power}>{power(lang, session.power_w)}</Fact>
          )}
          <Fact label={t.stations.since}>
            <LocalTime lang={lang} at={session.started_at} />
          </Fact>
        </dl>
      )}
      {station.online &&
        connectors
          .filter(({ error }) => error)
          .map(({ connector, error }) => (
            <p key={connector} className="text-sm text-danger wrap-anywhere">
              {fill(t.stations.error, { error: error! })}
            </p>
          ))}
      {several && station.online && (
        <ul className="flex flex-col gap-1 text-sm">
          {connectors.map(({ connector, status }) => (
            <li key={connector} className="flex justify-between gap-4">
              <span className="text-muted">{fill(t.stations.cable, { number: String(connector) })}</span>
              {t.statuses[status]}
            </li>
          ))}
        </ul>
      )}
      <Reserving
        {...{ t, lang, evse, reservation, hidden }}
        target={station.online && reserving ? target : undefined}
        cards={status === "available" ? cards : undefined}
      />
      {target && station.online && (
        <div className="mt-auto">
          <Commands t={t} target={target} buttons={buttons} />
        </div>
      )}
    </section>
  );
}

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col">
      <dt className="text-muted">{label}</dt>
      <dd className="font-medium tabular-nums">{children}</dd>
    </div>
  );
}

function Details({ t, lang, station }: { t: Dictionary; lang: Locale; station: Station }) {
  const s = t.stations;
  const facts: [string, React.ReactNode][] = [
    [s.identity, station.identity],
    [s.vendor, station.vendor],
    [s.model, station.model],
    [s.serial, station.serial_number],
    [s.firmware, station.firmware_version],
    [s.protocol, station.ocpp_version],
    [s.cardList, station.ocpp_version && (station.keeps_cards ? s.cardListKept : s.cardListMissing)],
    [s.lastSeen, station.last_seen_at && <LocalTime key="seen" lang={lang} at={station.last_seen_at} />],
  ];
  return <Rows rows={facts} />;
}
