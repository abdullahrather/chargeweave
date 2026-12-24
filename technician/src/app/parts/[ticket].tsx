import { useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { Card, goBack, Screen } from '@/components/screen';
import { Button, Chip, Field, Text } from '@/components/ui';
import { fill, plural, useText } from '@/i18n';
import type { Part } from '@/lib/api/client';
import { setPartPlace, usePhone } from '@/lib/phone';
import { countParts, work } from '@/lib/sync';
import { countIn } from '@/lib/tickets';

/** More than this nobody reads through. */
const MANY = 30;
/** What the server takes at once. */
const MOST = 100_000;

/** Notes a spare part that a ticket used. */
export default function AddPartScreen() {
  const { t } = useText();
  const { ticket: id } = useLocalSearchParams<{ ticket: string }>();
  const { copies, changes, parts, partPlace } = usePhone();
  const [typed, setTyped] = useState('');
  const [chosen, setChosen] = useState<string>();
  const [count, setCount] = useState(1);
  const organisation = copies.find(({ ticket }) => ticket.id === id)?.organisation;
  useEffect(() => {
    if (organisation) void countParts(organisation);
  }, [organisation]);
  const place = parts?.places.find((some) => some.id === partPlace) ?? parts?.places[0];
  if (!organisation || !place || parts?.organisation !== organisation) {
    return (
      <Screen>
        <Text>{t.tickets.gone}</Text>
      </Screen>
    );
  }
  const words = typed.trim().toLowerCase();
  const left = (part: Part) => countIn(part, place.id, changes);
  const found = parts.all
    .filter(({ name, number }) => `${name} ${number ?? ''}`.toLowerCase().includes(words))
    // First what is there. Otherwise they stay in the server's order.
    .sort((one, other) => Number(left(other) > 0) - Number(left(one) > 0));
  const choose = (part: string) => {
    setChosen(part);
    setCount(1);
  };
  const use = ({ id: part, name, number }: Part) => {
    setPartPlace(place.id);
    work(organisation, id, { kind: 'part', part, name, number, place: place.id, from: place.name, count });
    goBack();
  };
  return (
    <Screen>
      <Text size="title" weight="bold" accessibilityRole="header">
        {t.parts.addTitle}
      </Text>
      <View style={styles.group}>
        <Text weight="medium">{t.parts.from}</Text>
        <View style={styles.row}>
          {parts.places.map((some) => (
            <Chip key={some.id} label={some.name} chosen={some.id === place.id} onPress={() => setPartPlace(some.id)} />
          ))}
        </View>
      </View>
      <Field label={t.parts.search} value={typed} onChangeText={setTyped} autoCorrect={false} maxLength={100} />
      <View style={styles.group}>
        {found.slice(0, MANY).map((part) => (
          <Card key={part.id}>
            <Pressable accessibilityRole="button" accessibilityState={{ expanded: part.id === chosen }} onPress={() => choose(part.id)} style={styles.part}>
              <Text weight="medium">{part.name}</Text>
              <Text size="small" tone="muted">
                {[part.number, fill(t.parts.left, { count: left(part) })].filter(Boolean).join(' · ')}
              </Text>
            </Pressable>
            {part.id === chosen && (
              <View style={styles.row}>
                <Button label="−" name={t.parts.fewer} disabled={count === 1} onPress={() => setCount(count - 1)} />
                <Button label="+" name={t.parts.another} disabled={count === MOST} onPress={() => setCount(count + 1)} />
                <Button kind="primary" label={fill(t.parts.use, { count })} onPress={() => use(part)} />
              </View>
            )}
          </Card>
        ))}
        {found.length === 0 && <Text tone="muted">{t.parts.none}</Text>}
        {found.length > MANY && <Text tone="muted">{plural(t.parts.more, found.length - MANY)}</Text>}
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  group: { gap: 10 },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  part: { gap: 2, minHeight: 44, justifyContent: 'center' },
});
