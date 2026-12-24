import { Link, type Href } from 'expo-router';
import { Pressable, StyleSheet, View } from 'react-native';

import { Card } from '@/components/screen';
import { Text } from '@/components/ui';
import { fill, useText } from '@/i18n';
import type { Ticket } from '@/lib/api/client';
import { day } from '@/lib/format';
import { isLate, progressOf } from '@/lib/tickets';

/** One of the person's tickets in a list. */
export function TicketCard({ ticket, unsent }: { ticket: Ticket; unsent: boolean }) {
  const { t, lang } = useText();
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

const styles = StyleSheet.create({
  between: { flexDirection: 'row', justifyContent: 'space-between', gap: 12 },
  pressed: { opacity: 0.7 },
});
