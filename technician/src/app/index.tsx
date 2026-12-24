import { Link, type Href } from 'expo-router';
import { useState } from 'react';
import { Pressable, RefreshControl, StyleSheet, View } from 'react-native';

import { Card, Screen, Section } from '@/components/screen';
import { SyncLine } from '@/components/sync-line';
import { Logo, Text } from '@/components/ui';
import { Workplace } from '@/components/workplace';
import { fill, useText } from '@/i18n';
import type { Ticket } from '@/lib/api/client';
import { day } from '@/lib/format';
import { usePhone } from '@/lib/phone';
import { sync } from '@/lib/sync';
import { isLate, progressOf, withChanges } from '@/lib/tickets';
import { themedStyles } from '@/theme';

/** The tickets of whoever is signed in, the most urgent first. */
export default function TicketsScreen() {
  const { t } = useText();
  const styles = useStyles();
  const { account, copies, changes, checkedAt } = usePhone();
  const [pulled, setPulled] = useState(false);
  if (!account) return null;
  const pull = async () => {
    setPulled(true);
    await sync();
    setPulled(false);
  };
  const tickets = copies.filter(({ organisation }) => organisation === account.organisation).map(({ ticket }) => withChanges(ticket, changes, account.user.name));
  const open = tickets.filter(({ state }) => state !== 'done');
  const done = tickets.filter(({ state }) => state === 'done');
  const chosen = account.organisations.find(({ id }) => id === account.organisation);
  const list = (some: Ticket[]) =>
    some.map((ticket) => <Row key={ticket.id} ticket={ticket} unsent={changes.some((change) => change.ticket === ticket.id)} />);
  return (
    <Screen start refresh={<RefreshControl refreshing={pulled} onRefresh={() => void pull()} />}>
      <View style={styles.head}>
        <Logo size={36} />
        <Text weight="medium" style={styles.grow} numberOfLines={1}>
          {chosen?.name ?? 'Chargeweave'}
        </Text>
        <Link href="/account" asChild>
          <Pressable accessibilityRole="link" hitSlop={12}>
            <Text weight="medium" tone="link">
              {t.account.title}
            </Text>
          </Pressable>
        </Link>
      </View>
      <SyncLine />
      {chosen ? (
        <>
          <Text size="title" weight="bold" accessibilityRole="header">
            {t.tickets.title}
          </Text>
          {open.length > 0 ? list(open) : checkedAt && <Text tone="muted">{t.tickets.none}</Text>}
          {done.length > 0 && <Section title={t.tickets.done}>{list(done)}</Section>}
        </>
      ) : (
        <Section title={t.account.choose}>
          <Workplace account={account} />
        </Section>
      )}
    </Screen>
  );
}

function Row({ ticket, unsent }: { ticket: Ticket; unsent: boolean }) {
  const { t, lang } = useText();
  const styles = useStyles();
  const { all, answered } = progressOf(ticket.checklists.flatMap(({ steps }) => steps));
  const late = isLate(ticket);
  const pressing = ticket.priority === 'urgent' || ticket.priority === 'high';
  return (
    <Link href={`/tickets/${ticket.id}` as Href} asChild>
      <Pressable accessibilityRole="link" style={({ pressed }) => pressed && styles.pressed}>
        <Card>
          <View style={styles.between}>
            <Text size="small" tone="muted">
              #{ticket.number} · {t.tickets.kinds[ticket.kind]}
            </Text>
            <Text size="small" weight="medium">
              {t.tickets.states[ticket.state]}
            </Text>
          </View>
          <Text weight="bold">{ticket.title}</Text>
          <Text tone="muted">
            {ticket.site} · {ticket.station ?? t.tickets.wholeSite}
          </Text>
          {ticket.state !== 'done' && (pressing || ticket.due_on) && (
            <Text size="small" weight="medium" tone={late || ticket.priority === 'urgent' ? 'danger' : 'text'}>
              {[pressing && t.tickets.priorities[ticket.priority], ticket.due_on && fill(late ? t.tickets.late : t.tickets.due, { day: day(lang, ticket.due_on) })]
                .filter(Boolean)
                .join(' · ')}
            </Text>
          )}
          {all > 0 && (
            <Text size="small" tone="muted">
              {fill(t.steps.progress, { answered, all })}
            </Text>
          )}
          {unsent && (
            <Text size="small" weight="medium">
              {t.unsent.title}
            </Text>
          )}
        </Card>
      </Pressable>
    </Link>
  );
}

const useStyles = themedStyles(() =>
  StyleSheet.create({
    head: { flexDirection: 'row', alignItems: 'center', gap: 12 },
    grow: { flex: 1 },
    between: { flexDirection: 'row', justifyContent: 'space-between', gap: 12 },
    pressed: { opacity: 0.7 },
  }),
);
