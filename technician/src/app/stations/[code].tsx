import { router, useLocalSearchParams, type Href } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { Card, Screen, Section } from '@/components/screen';
import { TicketCard } from '@/components/ticket-card';
import { Button, Text } from '@/components/ui';
import { fill, useText } from '@/i18n';
import type { Station, TicketRow } from '@/lib/api/client';
import { usePhone } from '@/lib/phone';
import { findStation, takeOver, ticketsAt } from '@/lib/sync';
import { withChanges } from '@/lib/tickets';

/** The station whose sign somebody has scanned, and what is to be done there. */
export default function StationScreen() {
  const { t } = useText();
  const { code } = useLocalSearchParams<{ code: string }>();
  const organisation = usePhone().account?.organisation;
  const [station, setStation] = useState<Station | 'searching' | 'unknown' | 'unreachable'>('searching');
  useEffect(() => {
    if (organisation) void findStation(organisation, code).then((found) => setStation(found ?? (found === null ? 'unknown' : 'unreachable')));
  }, [organisation, code]);
  return (
    <Screen>
      {typeof station === 'string' ? (
        <Text accessibilityRole={station === 'searching' ? undefined : 'alert'}>{fill(t.station[station], { code })}</Text>
      ) : (
        organisation && <Found station={station} organisation={organisation} />
      )}
    </Screen>
  );
}

function Found({ station, organisation }: { station: Station; organisation: string }) {
  const { t } = useText();
  const { account, copies, changes } = usePhone();
  // Undefined until there is an answer. Null: no connection.
  const [listed, setListed] = useState<TicketRow[] | null>();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    void ticketsAt(organisation, station.id).then((tickets) => setListed(tickets ?? null));
  }, [organisation, station.id]);
  const mine = copies
    .map(({ ticket }) => withChanges(ticket, changes, account?.user.name ?? ''))
    .filter((ticket) => ticket.station_id === station.id && ticket.state !== 'done');
  // What was finished on this phone isn't open, even if the server doesn't know that yet.
  const others = (listed ?? []).filter(({ id }) => !copies.some(({ ticket }) => ticket.id === id));
  const take = async (ticket: string) => {
    setBusy(true);
    setFailed(false);
    if (await takeOver(organisation, ticket)) router.push(`/tickets/${ticket}` as Href);
    else setFailed(true);
    setBusy(false);
  };
  const facts = [
    [t.station.identity, station.identity],
    [t.station.device, [station.vendor, station.model].filter(Boolean).join(' ')],
    [t.station.serial, station.serial_number],
    [t.station.firmware, station.firmware_version],
  ].filter(([, value]) => value);
  return (
    <>
      <View>
        <Text size="title" weight="bold" accessibilityRole="header">
          {station.name}
        </Text>
        <Text>{[station.site, station.address].filter(Boolean).join(' · ')}</Text>
      </View>
      <Card>
        {facts.map(([name, value]) => (
          <Text key={name}>
            <Text tone="muted">{name}: </Text>
            {value}
          </Text>
        ))}
      </Card>
      <Section title={t.station.tickets}>
        {listed === null && <Text tone="muted">{t.station.offline}</Text>}
        {mine.map((ticket) => (
          <TicketCard key={ticket.id} ticket={ticket} unsent={changes.some((change) => change.ticket === ticket.id)} />
        ))}
        {others.map((ticket) => (
          <Card key={ticket.id}>
            <Text size="small" tone="muted">
              #{ticket.number} · {t.tickets.kinds[ticket.kind]} · {t.tickets.priorities[ticket.priority]}
            </Text>
            <Text weight="bold">{ticket.title}</Text>
            <Text tone="muted">{ticket.assignee ? fill(t.station.of, { name: ticket.assignee }) : t.station.free}</Text>
            <Button
              label={ticket.assigned_to ? t.station.takeOver : t.station.take}
              name={`${ticket.assigned_to ? t.station.takeOver : t.station.take}: ${ticket.title}`}
              disabled={busy}
              onPress={() => void take(ticket.id)}
            />
          </Card>
        ))}
        {listed && mine.length + others.length === 0 && <Text tone="muted">{t.station.none}</Text>}
        {failed && (
          <Text tone="danger" accessibilityRole="alert">
            {t.station.failed}
          </Text>
        )}
      </Section>
    </>
  );
}
