import { router } from 'expo-router';
import { StyleSheet, View } from 'react-native';

import { Card, Section } from '@/components/screen';
import { Button, Text } from '@/components/ui';
import { fill, useText } from '@/i18n';
import type { Ticket, UsedPart } from '@/lib/api/client';
import { dropChange, usePhone } from '@/lib/phone';
import { work } from '@/lib/sync';

/** The spare parts that a ticket used, with the way to add more. */
export function UsedParts({ organisation, ticket }: { organisation: string; ticket: Ticket }) {
  const { t } = useText();
  const { changes, parts } = usePhone();
  // A copy that an older version of the app kept has no parts.
  const used = ticket.parts ?? [];
  const closed = ticket.state === 'done';
  const some = parts?.organisation === organisation && parts.all.length > 0 && parts.places.length > 0;
  if (used.length === 0 && (closed || !some)) return null;
  const giveBack = ({ id, part }: UsedPart) => {
    // What the server never got doesn't have to be put back there.
    if (changes.some((change) => change.id === id)) dropChange(id);
    else work(organisation, ticket.id, { kind: 'unpart', use: id, name: part });
  };
  return (
    <Section title={t.parts.title}>
      {used.map((use) => (
        <Card key={use.id}>
          <View style={styles.words}>
            <Text weight="medium">{use.part}</Text>
            <Text size="small" tone="muted">
              {[use.number, fill(t.parts.used, { count: use.count, place: use.place })].filter(Boolean).join(' · ')}
            </Text>
          </View>
          {!closed && <Button label={t.parts.giveBack} name={fill(t.parts.giveBackOf, { name: use.part })} onPress={() => giveBack(use)} />}
        </Card>
      ))}
      {!closed && some && <Button label={t.parts.add} onPress={() => router.push({ pathname: '/parts/[ticket]', params: { ticket: ticket.id } })} />}
    </Section>
  );
}

const styles = StyleSheet.create({ words: { gap: 2 } });
