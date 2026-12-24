import { Link, router } from 'expo-router';
import { useState } from 'react';
import { Pressable, RefreshControl, StyleSheet, View } from 'react-native';

import { Screen, Section } from '@/components/screen';
import { SyncLine } from '@/components/sync-line';
import { TicketCard } from '@/components/ticket-card';
import { Button, Logo, Text } from '@/components/ui';
import { Workplace } from '@/components/workplace';
import { useText } from '@/i18n';
import type { Ticket } from '@/lib/api/client';
import { usePhone } from '@/lib/phone';
import { sync } from '@/lib/sync';
import { withChanges } from '@/lib/tickets';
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
    some.map((ticket) => <TicketCard key={ticket.id} ticket={ticket} unsent={changes.some((change) => change.ticket === ticket.id)} />);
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
          <Button label={t.scan.title} onPress={() => router.push('/scan')} />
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

const useStyles = themedStyles(() =>
  StyleSheet.create({
    head: { flexDirection: 'row', alignItems: 'center', gap: 12 },
    grow: { flex: 1 },
  }),
);
